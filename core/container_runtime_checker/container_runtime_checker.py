"""
container_runtime_checker.py — Audits container and runtime configuration.

AI-generated Dockerfiles and K8s manifests are dangerous in production:
  - Run as root (security risk)
  - No resource limits (noisy neighbor / OOM kill)
  - No health checks (K8s can't detect failures)
  - Use :latest tag (unpredictable deployments)
  - No multi-stage builds (bloated images, dev tools in prod)
  - No .dockerignore (secrets and dev files in image)
  - No read-only filesystem (exploitable)
  - No non-root user (privilege escalation)
  - No network policies (lateral movement)
  - Secrets in environment variables (leaked in `kubectl describe pod`)

Industry Standards:
  - CIS Kubernetes Benchmark
  - Docker Security Best Practices
  - NIST SP 800-190 (Application Container Security)
  - Pod Security Standards (Restricted profile)
"""

import re
from pathlib import Path
from typing import Dict, List


DOCKERFILE_CHECKS = {
    "non_root_user": {
        "patterns": [r'^USER\s+(?!root|0\b)', r'^USER\s+\d{4,}'],
        "severity": "HIGH",
        "message": "Container runs as root — privilege escalation risk if exploited",
        "fix": "Add `USER 1001` (non-root UID) before the CMD/ENTRYPOINT instruction.",
    },
    "multi_stage_build": {
        "patterns": [r'FROM\s+\S+\s+AS\s+\w+', r'FROM\s+\S+\s+as\s+\w+'],
        "severity": "MEDIUM",
        "message": "No multi-stage build — dev tools, test deps, and source code in production image",
        "fix": "Use multi-stage: `FROM python:3.11 AS builder` then `FROM python:3.11-slim AS runtime`. "
               "Copy only the built artifact into the final stage.",
    },
    "no_latest_tag": {
        "patterns": [r'^FROM\s+[^:]+(?::(?!latest)\S+)?$'],
        "negative_patterns": [r'^FROM\s+\S+:latest'],
        "severity": "HIGH",
        "message": ":latest tag used — builds are not reproducible, silent breaking changes",
        "fix": "Pin all base images: `FROM python:3.11.9-slim` not `FROM python:latest`.",
    },
    "healthcheck": {
        "patterns": [r'^HEALTHCHECK\s'],
        "severity": "MEDIUM",
        "message": "No HEALTHCHECK instruction — Docker cannot detect a hung container",
        "fix": "Add: `HEALTHCHECK --interval=30s --timeout=5s CMD curl -f http://localhost:8080/health || exit 1`",
    },
    "dockerignore": {
        "file_check": ".dockerignore",
        "severity": "HIGH",
        "message": "No .dockerignore — .env files, credentials, and test data may be in the image",
        "fix": "Create .dockerignore with: .env, .git, __pycache__, *.pyc, tests/, .venv, node_modules",
    },
    "no_apt_cache": {
        "negative_patterns": [r'apt-get install(?!.*--no-install-recommends)', r'apt install '],
        "severity": "LOW",
        "message": "apt-get without --no-install-recommends — bloated image",
        "fix": "Use: `apt-get install -y --no-install-recommends` and add `&& rm -rf /var/lib/apt/lists/*`",
    },
}

K8S_CHECKS = {
    "resource_limits": {
        "patterns": [r'resources:', r'limits:', r'memory:', r'cpu:'],
        "severity": "CRITICAL",
        "message": "No resource limits in K8s manifests — pod can consume all node resources (OOM kill / noisy neighbor)",
        "fix": "Set resources.limits.memory and resources.requests.cpu/memory on every container spec.",
    },
    "security_context": {
        "patterns": [r'securityContext:', r'runAsNonRoot', r'runAsUser'],
        "severity": "HIGH",
        "message": "No securityContext — pods run with default (overprivileged) security settings",
        "fix": "Add securityContext: runAsNonRoot: true, runAsUser: 1001, readOnlyRootFilesystem: true",
    },
    "liveness_probe": {
        "patterns": [r'livenessProbe:'],
        "severity": "HIGH",
        "message": "No livenessProbe — K8s cannot detect hung processes and will not restart them",
        "fix": "Add livenessProbe with httpGet /healthz/live or exec command.",
    },
    "readiness_probe": {
        "patterns": [r'readinessProbe:'],
        "severity": "HIGH",
        "message": "No readinessProbe — traffic routed before app is ready, causing 502s on deploy",
        "fix": "Add readinessProbe with httpGet /healthz/ready. Fails until DB connections are established.",
    },
    "no_privileged": {
        "negative_patterns": [r'privileged:\s*true'],
        "severity": "CRITICAL",
        "message": "privileged: true — container has full host access",
        "fix": "Remove privileged: true. Use specific capabilities instead if needed.",
    },
    "image_pull_policy": {
        "negative_patterns": [r'imagePullPolicy:\s*Always.*latest|image:.*:latest'],
        "patterns": [r'imagePullPolicy:\s*IfNotPresent'],
        "severity": "MEDIUM",
        "message": "No explicit imagePullPolicy or using :latest — may pull unexpected image versions",
        "fix": "Set imagePullPolicy: IfNotPresent with a pinned image digest.",
    },
    "secrets_as_envvars": {
        "negative_patterns": [r'secretKeyRef:', r'valueFrom:\s*\n\s*secretKeyRef:'],
        "severity": "HIGH",
        "message": "Secrets likely hardcoded as env vars in manifests instead of K8s Secrets",
        "fix": "Use secretKeyRef: to reference K8s Secrets. Never put literal secret values in YAML.",
    },
}

RUNTIME_PATTERNS = {
    "kubernetes_manifests": [r'apiVersion:', r'kind:\s*(Deployment|Service|Pod|StatefulSet)'],
    "helm_chart": [r'Chart\.yaml', r'values\.yaml', r'templates/'],
    "docker_compose": [r'docker-compose', r'services:', r'version:\s*["\']'],
    "dockerfile": [r'^FROM\s', r'^RUN\s', r'^COPY\s', r'^CMD\s'],
}


class ContainerRuntimeChecker:
    """
    Audits Dockerfile, K8s manifests, and Helm charts against container security
    and runtime best practices.
    """

    def __init__(self, project_path: str, scan_result: Dict):
        self.project_path = Path(project_path)
        self.scan_result = scan_result
        self.findings: List[Dict] = []

    def check(self) -> Dict:
        dockerfile_content = self._find_dockerfile()
        k8s_content = self._find_k8s_manifests()

        dockerfile_result = self._check_dockerfile(dockerfile_content)
        k8s_result = self._check_k8s(k8s_content)
        runtime_type = self._detect_runtime_type()

        if not dockerfile_content and not k8s_content:
            self._add("NO_CONTAINER_CONFIG", "MEDIUM",
                "No Dockerfile or Kubernetes manifests found",
                "If this service will be containerized (it should be), create a Dockerfile "
                "and Kubernetes deployment manifest.")
            return self._result(0, dockerfile_result, k8s_result, runtime_type)

        score = self._compute_score(dockerfile_result, k8s_result)
        return self._result(score, dockerfile_result, k8s_result, runtime_type)

    def _find_dockerfile(self) -> str:
        for file_meta in self.scan_result.get("files", []):
            if "dockerfile" in file_meta["path"].lower() or file_meta["path"].endswith("Dockerfile"):
                return file_meta.get("content", "")

        dockerfile = self.project_path / "Dockerfile"
        if dockerfile.exists():
            return dockerfile.read_text(encoding="utf-8", errors="ignore")
        return ""

    def _find_k8s_manifests(self) -> str:
        combined = []
        k8s_dirs = ["k8s", "kubernetes", "manifests", "deploy", "helm", ".helm"]

        for file_meta in self.scan_result.get("files", []):
            path = file_meta["path"].lower()
            content = file_meta.get("content", "")
            if (any(d in path for d in k8s_dirs) or path.endswith((".yaml", ".yml"))) and \
               re.search(r'apiVersion:|kind:', content):
                combined.append(content)

        return "\n".join(combined)

    def _check_dockerfile(self, content: str) -> Dict:
        if not content:
            return {"found": False, "checks": {}}

        checks = {}
        lines = content.splitlines()
        content_upper = "\n".join(line.upper() for line in lines)

        for check_name, check in DOCKERFILE_CHECKS.items():
            if "file_check" in check:
                # Check for .dockerignore existence
                di = self.project_path / check["file_check"]
                checks[check_name] = di.exists()
                if not di.exists():
                    self._add(f"DOCKER_{check_name.upper()}", check["severity"],
                              check["message"], check["fix"])
                continue

            patterns = check.get("patterns", [])
            neg_patterns = check.get("negative_patterns", [])

            positive_hit = any(
                re.search(p, content, re.IGNORECASE | re.MULTILINE)
                for p in patterns
            )
            negative_hit = any(
                re.search(p, content, re.IGNORECASE | re.MULTILINE)
                for p in neg_patterns
            )

            if neg_patterns and not patterns:
                passed = not negative_hit
            elif patterns and neg_patterns:
                passed = positive_hit and not negative_hit
            else:
                passed = positive_hit

            checks[check_name] = passed
            if not passed:
                self._add(f"DOCKER_{check_name.upper()}", check["severity"],
                          check["message"], check["fix"])

        return {"found": True, "checks": checks}

    def _check_k8s(self, content: str) -> Dict:
        if not content:
            return {"found": False, "checks": {}}

        checks = {}
        for check_name, check in K8S_CHECKS.items():
            patterns = check.get("patterns", [])
            neg_patterns = check.get("negative_patterns", [])

            positive_hit = any(
                re.search(p, content, re.IGNORECASE | re.MULTILINE)
                for p in patterns
            )
            negative_hit = any(
                re.search(p, content, re.IGNORECASE | re.MULTILINE)
                for p in neg_patterns
            )

            if neg_patterns and not patterns:
                passed = not negative_hit
            elif patterns and neg_patterns:
                passed = positive_hit and not negative_hit
            else:
                passed = positive_hit

            checks[check_name] = passed
            if not passed:
                self._add(f"K8S_{check_name.upper()}", check["severity"],
                          check["message"], check["fix"])

        return {"found": True, "checks": checks}

    def _detect_runtime_type(self) -> List[str]:
        detected = []
        all_content = "\n".join(f.get("content", "") for f in self.scan_result.get("files", []))
        for rt, patterns in RUNTIME_PATTERNS.items():
            if any(re.search(p, all_content, re.IGNORECASE | re.MULTILINE) for p in patterns):
                detected.append(rt)
        return detected

    def _compute_score(self, dockerfile_result: Dict, k8s_result: Dict) -> float:
        scores = []
        if dockerfile_result.get("found"):
            checks = dockerfile_result["checks"]
            passed = sum(1 for v in checks.values() if v)
            total = max(len(checks), 1)
            scores.append((passed / total) * 100)

        if k8s_result.get("found"):
            checks = k8s_result["checks"]
            # Weight critical K8s checks more heavily
            critical = ["resource_limits", "liveness_probe", "readiness_probe", "security_context"]
            critical_passed = sum(1 for k, v in checks.items() if k in critical and v)
            other_passed = sum(1 for k, v in checks.items() if k not in critical and v)
            total = len(checks)
            scores.append(((critical_passed * 1.5 + other_passed) / max(total * 1.5, 1)) * 100)

        return round(sum(scores) / max(len(scores), 1), 1)

    def _result(self, score: float, dockerfile: Dict, k8s: Dict, runtime: List) -> Dict:
        return {
            "score": score,
            "dockerfile": dockerfile,
            "kubernetes": k8s,
            "runtime_types_detected": runtime,
            "findings": self.findings,
            "verdict": self._verdict(score),
        }

    def _add(self, category: str, severity: str, message: str, fix: str):
        self.findings.append({
            "category": category, "severity": severity,
            "message": message, "fix": fix,
            "source": "CONTAINER_RUNTIME_CHECKER"
        })

    def _verdict(self, score: float) -> str:
        if score >= 80: return "✅ CONTAINER HARDENED"
        if score >= 55: return "⚡ CONTAINER ADEQUATE — security gaps present"
        if score >= 25: return "⚠️  CONTAINER RISKY — privilege and resource issues"
        return "🚨 CONTAINER INSECURE — do not run in production as-is"
