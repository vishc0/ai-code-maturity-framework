"""
cicd_analyzer.py — Audits CI/CD pipeline maturity against industry standards.

Modern CI/CD pipeline checklist (2024/2025 standards):
  - Build: lint, type check, unit test on every PR
  - Security gates: SAST (Bandit/Semgrep), dependency scanning (Safety/Snyk), secrets scanning
  - Quality gates: coverage threshold, maturity score threshold
  - Container: image build, vulnerability scan (Trivy/Grype), image signing
  - Deployment: environment promotion (dev→staging→prod), rollback capability
  - Observability: deployment markers pushed to metrics/tracing platform
  - Compliance: SBOM generation, license check, audit trail

Pipeline patterns detected:
  - GitHub Actions, GitLab CI, Jenkins, CircleCI, Azure DevOps, Tekton
"""

import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple


CI_FILE_PATTERNS = [
    ".github/workflows/*.yml",
    ".github/workflows/*.yaml",
    ".gitlab-ci.yml",
    "Jenkinsfile",
    ".circleci/config.yml",
    "azure-pipelines.yml",
    ".tekton/*.yaml",
    "cloudbuild.yaml",
    ".drone.yml",
]

# What to look for inside CI files
GATE_PATTERNS = {
    "lint": [r'flake8', r'pylint', r'ruff', r'eslint', r'checkstyle', r'golint', r'hadolint'],
    "type_check": [r'mypy', r'pyright', r'tsc\b', r'typescript'],
    "unit_tests": [r'pytest', r'unittest', r'jest\b', r'mocha', r'junit', r'go test', r'mvn test'],
    "coverage": [r'coverage', r'--cov', r'codecov', r'coveralls', r'istanbul'],
    "coverage_threshold": [r'--cov-fail-under', r'coverage.*threshold', r'fail.under', r'min.*coverage'],
    "sast": [r'bandit', r'semgrep', r'sonarqube', r'checkmarx', r'veracode', r'snyk.*code'],
    "dependency_scan": [r'safety\b', r'snyk', r'dependabot', r'pip.audit', r'retire\.js', r'owasp'],
    "secrets_scan": [r'trufflehog', r'gitleaks', r'detect-secrets', r'git.secrets', r'ggshield'],
    "container_scan": [r'trivy', r'grype', r'clair', r'anchore', r'snyk.*container'],
    "image_signing": [r'cosign', r'notary', r'sigstore', r'sign.*image'],
    "sbom": [r'sbom', r'syft', r'cyclonedx', r'spdx'],
    "deployment_staging": [r'staging', r'stage\b', r'preprod', r'uat'],
    "deployment_prod": [r'prod\b', r'production', r'deploy.*prod'],
    "rollback": [r'rollback', r'undo.*deploy', r'helm.*rollback', r'previous.*version'],
    "approval_gates": [r'approve', r'manual.*trigger', r'environment:.*protection', r'reviewers'],
    "notifications": [r'slack', r'teams', r'pagerduty', r'notify', r'alert'],
    "artifact_cache": [r'cache:', r'restore-cache', r'save-cache'],
    "matrix_build": [r'matrix:', r'strategy:\s*matrix'],
}


class CICDAnalyzer:
    """
    Discovers CI/CD configuration files and audits them against
    modern pipeline engineering standards.
    """

    def __init__(self, project_path: str, scan_result: Dict):
        self.project_path = Path(project_path)
        self.scan_result = scan_result
        self.ci_files: List[Dict] = []
        self.findings: List[Dict] = []

    def analyze(self) -> Dict:
        self._discover_ci_files()

        if not self.ci_files:
            self._add_finding("NO_CI_CD_PIPELINE", "CRITICAL",
                "No CI/CD pipeline configuration found",
                "Create .github/workflows/ci.yml (GitHub Actions) or equivalent. "
                "Every project needs automated build, test, and security gates.")
            return self._result(0.0)

        combined_content = "\n".join(f["content"] for f in self.ci_files)
        gate_results = self._check_gates(combined_content)
        score = self._compute_score(gate_results)

        self._generate_findings(gate_results)

        return self._result(score, gate_results)

    def _discover_ci_files(self):
        for file_meta in self.scan_result.get("files", []):
            path = file_meta["path"]
            if any(keyword in path.lower() for keyword in
                   ["workflow", "jenkins", "gitlab-ci", "circleci", "azure-pipeline",
                    "tekton", "cloudbuild", "drone"]):
                self.ci_files.append({
                    "path": path,
                    "content": file_meta.get("content", ""),
                    "platform": self._detect_platform(path),
                })

        # Also check filesystem directly for common locations
        for check_path in [
            ".github/workflows", ".gitlab-ci.yml", "Jenkinsfile",
            ".circleci/config.yml", "azure-pipelines.yml"
        ]:
            full = self.project_path / check_path
            if full.exists() and full not in [Path(f["path"]) for f in self.ci_files]:
                try:
                    if full.is_file():
                        content = full.read_text(encoding="utf-8", errors="ignore")
                        self.ci_files.append({
                            "path": str(check_path),
                            "content": content,
                            "platform": self._detect_platform(str(check_path)),
                        })
                    elif full.is_dir():
                        for wf in full.glob("*.yml"):
                            content = wf.read_text(encoding="utf-8", errors="ignore")
                            self.ci_files.append({
                                "path": str(wf.relative_to(self.project_path)),
                                "content": content,
                                "platform": "github_actions",
                            })
                except Exception:
                    pass

    def _detect_platform(self, path: str) -> str:
        path_lower = path.lower()
        if "github" in path_lower: return "github_actions"
        if "gitlab" in path_lower: return "gitlab_ci"
        if "jenkins" in path_lower: return "jenkins"
        if "circle" in path_lower: return "circleci"
        if "azure" in path_lower: return "azure_devops"
        if "tekton" in path_lower: return "tekton"
        return "unknown"

    def _check_gates(self, content: str) -> Dict[str, bool]:
        return {
            gate: any(
                re.search(pattern, content, re.IGNORECASE)
                for pattern in patterns
            )
            for gate, patterns in GATE_PATTERNS.items()
        }

    def _compute_score(self, gates: Dict[str, bool]) -> float:
        # Weighted scoring — security and test gates worth more
        weights = {
            "lint": 5, "type_check": 5, "unit_tests": 10, "coverage": 8,
            "coverage_threshold": 7, "sast": 10, "dependency_scan": 10,
            "secrets_scan": 10, "container_scan": 8, "image_signing": 5,
            "sbom": 4, "deployment_staging": 5, "deployment_prod": 5,
            "rollback": 5, "approval_gates": 5, "notifications": 2,
            "artifact_cache": 2, "matrix_build": 2,
        }
        total_weight = sum(weights.values())
        earned = sum(weights.get(gate, 1) for gate, present in gates.items() if present)
        return round(min(100, (earned / total_weight) * 100), 1)

    def _generate_findings(self, gates: Dict[str, bool]):
        missing_critical = [
            ("unit_tests", "CRITICAL", "No test execution in CI pipeline",
             "Add `pytest` or equivalent as a required CI step. Tests must block merge on failure."),
            ("sast", "HIGH", "No SAST (Static Application Security Testing) in pipeline",
             "Add Bandit (Python) or Semgrep: `bandit -r . -ll` as a CI gate."),
            ("dependency_scan", "HIGH", "No dependency vulnerability scanning",
             "Add `pip-audit` or `safety check` to detect CVEs in dependencies on every build."),
            ("secrets_scan", "HIGH", "No secrets scanning in pipeline",
             "Add Gitleaks or TruffleHog: prevents committing API keys, tokens, passwords."),
            ("coverage", "MEDIUM", "No test coverage reporting",
             "Add `pytest --cov=. --cov-report=xml` and upload to Codecov or similar."),
            ("coverage_threshold", "MEDIUM", "No minimum coverage threshold enforced",
             "Add `--cov-fail-under=70` to fail the build if coverage drops below threshold."),
            ("container_scan", "MEDIUM", "No container image vulnerability scanning",
             "Add Trivy: `trivy image your-image:tag` before pushing to registry."),
            ("approval_gates", "MEDIUM", "No deployment approval gates detected",
             "Add required reviewers for production deployments in GitHub branch protection rules."),
            ("rollback", "MEDIUM", "No rollback capability detected in pipeline",
             "Implement Helm rollback or blue-green deployment. Every prod deploy must be reversible."),
        ]
        for gate, severity, message, fix in missing_critical:
            if not gates.get(gate):
                self._add_finding(f"MISSING_{gate.upper()}", severity, message, fix)

    def _result(self, score: float, gates: Dict = None) -> Dict:
        return {
            "score": score,
            "ci_files_found": len(self.ci_files),
            "platforms_detected": list({f["platform"] for f in self.ci_files}),
            "gates": gates or {},
            "findings": self.findings,
            "verdict": self._verdict(score),
        }

    def _add_finding(self, category: str, severity: str, message: str, fix: str):
        self.findings.append({
            "category": category, "severity": severity,
            "message": message, "fix": fix,
            "source": "CICD_ANALYZER"
        })

    def _verdict(self, score: float) -> str:
        if score >= 80: return "✅ MATURE PIPELINE"
        if score >= 55: return "⚡ FUNCTIONAL PIPELINE — security gaps present"
        if score >= 25: return "⚠️  BASIC PIPELINE — missing critical gates"
        return "🚨 NO EFFECTIVE PIPELINE — code ships without automated gates"
