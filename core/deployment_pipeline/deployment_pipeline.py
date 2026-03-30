"""
deployment_pipeline.py — Multi-environment deployment pipeline orchestrator.

Models and validates deployment pipelines that:
  1. Deploy sequentially (dev → staging → prod) OR in parallel to multiple envs
  2. Validate environment-specific config before each deployment
  3. Run smoke tests / health checks post-deploy
  4. Auto-rollback on failure with notification
  5. Enforce promotion gates between environments

Pipeline types supported:
  - SEQUENTIAL:  dev → staging → prod (each must pass before next)
  - PARALLEL:    deploy to multiple envs simultaneously (canary / ring)
  - BLUE_GREEN:  maintain two identical production environments
  - CANARY:      route % of traffic to new version progressively
  - RING:        dev → ring1(5%) → ring2(20%) → ring3(100%)

This module ANALYZES existing pipeline configs and GENERATES
missing pipeline configurations as YAML templates.
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional
import re
import yaml


class DeployStrategy(Enum):
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"
    BLUE_GREEN = "blue_green"
    CANARY = "canary"
    RING = "ring"
    UNKNOWN = "unknown"


class EnvTier(Enum):
    DEV = "dev"
    QA = "qa"
    STAGING = "staging"
    UAT = "uat"
    PREPROD = "preprod"
    PROD = "prod"
    DR = "dr"


# Environment promotion order (lower index = earlier in chain)
ENV_PROMOTION_ORDER = [
    EnvTier.DEV, EnvTier.QA, EnvTier.STAGING,
    EnvTier.UAT, EnvTier.PREPROD, EnvTier.PROD, EnvTier.DR
]

# Signals in CI/CD YAML that indicate environment-aware deployment
ENV_SIGNALS = {
    "dev":     [r'\bdev\b', r'development', r'sandbox'],
    "qa":      [r'\bqa\b', r'quality.assurance', r'test.env'],
    "staging": [r'\bstaging\b', r'\bstage\b', r'stg'],
    "uat":     [r'\buat\b', r'user.acceptance'],
    "preprod": [r'\bpreprod\b', r'pre.prod', r'pre-production'],
    "prod":    [r'\bprod\b', r'production', r'live'],
    "dr":      [r'\bdr\b', r'disaster.recovery', r'failover'],
}

STRATEGY_SIGNALS = {
    DeployStrategy.BLUE_GREEN: [r'blue.green', r'blue_green', r'swap.*slot', r'slot.*swap'],
    DeployStrategy.CANARY:     [r'canary', r'traffic.*weight', r'weight.*traffic', r'progressive'],
    DeployStrategy.RING:       [r'ring.*deploy', r'ring\d', r'ring.*\d+%'],
    DeployStrategy.PARALLEL:   [r'parallel.*deploy', r'matrix.*env', r'fan.*out'],
    DeployStrategy.SEQUENTIAL: [r'needs:', r'depends.*on', r'after.*deploy', r'promote'],
}

PROMOTION_GATE_SIGNALS = [
    r'needs:', r'depends_on:', r'when:\s*on_success',
    r'require.*approval', r'manual.*trigger', r'environment.*protection',
    r'gates?:', r'promotion.*criteria', r'quality.*gate',
]

PARALLEL_DEPLOY_SIGNALS = [
    r'matrix:\s*\n\s*env', r'parallel:\s*\n',
    r'strategy:\s*\n.*matrix', r'fan-out', r'multi.*region',
]


@dataclass
class EnvironmentDeployment:
    name: str
    tier: EnvTier
    has_config_validation: bool = False
    has_health_check: bool = False
    has_smoke_test: bool = False
    has_rollback: bool = False
    has_approval_gate: bool = False
    has_notification: bool = False
    config_sources: List[str] = field(default_factory=list)


@dataclass
class PipelineAnalysis:
    strategy: DeployStrategy
    environments: List[EnvironmentDeployment]
    has_promotion_gates: bool
    has_parallel_deploy: bool
    has_env_specific_config: bool
    missing_envs: List[str]
    score: float
    findings: List[Dict]


class DeploymentPipelineAnalyzer:
    """
    Analyzes deployment pipeline configuration files and produces
    a pipeline maturity assessment with gap analysis and generated templates.
    """

    def __init__(self, project_path: str, scan_result: Dict):
        self.project_path = Path(project_path)
        self.scan_result = scan_result
        self.findings: List[Dict] = []
        self._all_ci_content = self._collect_ci_content()

    def analyze(self) -> Dict:
        strategy = self._detect_strategy()
        envs = self._detect_environments()
        has_gates = self._has_promotion_gates()
        has_parallel = self._has_parallel_deploy()
        has_env_config = self._has_env_specific_config()
        missing = self._find_missing_environments(envs)

        self._generate_findings(strategy, envs, has_gates, has_parallel,
                                has_env_config, missing)

        score = self._compute_score(strategy, envs, has_gates,
                                    has_parallel, has_env_config)

        return {
            "score": score,
            "strategy": strategy.value,
            "environments_detected": [
                {
                    "name": e.name, "tier": e.tier.value,
                    "health_check": e.has_health_check,
                    "smoke_test": e.has_smoke_test,
                    "rollback": e.has_rollback,
                    "approval_gate": e.has_approval_gate,
                    "config_validation": e.has_config_validation,
                }
                for e in envs
            ],
            "environment_count": len(envs),
            "has_promotion_gates": has_gates,
            "has_parallel_deploy": has_parallel,
            "has_env_specific_config": has_env_config,
            "missing_recommended_envs": missing,
            "findings": self.findings,
            "verdict": self._verdict(score),
        }

    def _collect_ci_content(self) -> str:
        parts = []
        for f in self.scan_result.get("files", []):
            path = f["path"].lower()
            if any(k in path for k in ["workflow", "pipeline", "jenkins",
                                        "gitlab-ci", "circleci", "deploy",
                                        "tekton", "argocd", "helm"]):
                parts.append(f.get("content", ""))
        # Also read from filesystem
        for pattern in [".github/workflows", "deploy", "k8s", "helm"]:
            p = self.project_path / pattern
            if p.exists() and p.is_dir():
                for f in p.rglob("*.yml"):
                    try: parts.append(f.read_text(encoding="utf-8", errors="ignore"))
                    except: pass
                for f in p.rglob("*.yaml"):
                    try: parts.append(f.read_text(encoding="utf-8", errors="ignore"))
                    except: pass
        return "\n".join(parts)

    def _detect_strategy(self) -> DeployStrategy:
        content = self._all_ci_content
        for strategy, patterns in STRATEGY_SIGNALS.items():
            if any(re.search(p, content, re.IGNORECASE) for p in patterns):
                return strategy
        if re.search(r'needs:', content, re.IGNORECASE):
            return DeployStrategy.SEQUENTIAL
        return DeployStrategy.UNKNOWN

    def _detect_environments(self) -> List[EnvironmentDeployment]:
        content = self._all_ci_content
        detected = []
        for tier_name, patterns in ENV_SIGNALS.items():
            if any(re.search(p, content, re.IGNORECASE) for p in patterns):
                tier = EnvTier(tier_name)
                env = EnvironmentDeployment(name=tier_name, tier=tier)

                # Check per-env capabilities
                # Build a context window around env name mentions
                env_mentions = []
                for p in patterns:
                    for m in re.finditer(p, content, re.IGNORECASE):
                        start = max(0, m.start() - 300)
                        end = min(len(content), m.end() + 300)
                        env_mentions.append(content[start:end])

                env_context = "\n".join(env_mentions)
                env.has_health_check = bool(re.search(
                    r'health|readiness|liveness|smoke', env_context, re.IGNORECASE))
                env.has_smoke_test = bool(re.search(
                    r'smoke.test|post.deploy.test|deploy.test|sanity', env_context, re.IGNORECASE))
                env.has_rollback = bool(re.search(
                    r'rollback|revert|previous.*version|helm.*rollback', env_context, re.IGNORECASE))
                env.has_approval_gate = bool(re.search(
                    r'approval|approve|manual|require.*review', env_context, re.IGNORECASE))
                env.has_config_validation = bool(re.search(
                    r'config.*valid|env.*check|validate.*config|secret.*check', env_context, re.IGNORECASE))

                detected.append(env)

        # Sort by promotion order
        order = {t.value: i for i, t in enumerate(ENV_PROMOTION_ORDER)}
        detected.sort(key=lambda e: order.get(e.tier.value, 99))
        return detected

    def _has_promotion_gates(self) -> bool:
        return any(re.search(p, self._all_ci_content, re.IGNORECASE)
                   for p in PROMOTION_GATE_SIGNALS)

    def _has_parallel_deploy(self) -> bool:
        return any(re.search(p, self._all_ci_content, re.IGNORECASE)
                   for p in PARALLEL_DEPLOY_SIGNALS)

    def _has_env_specific_config(self) -> bool:
        content = self._all_ci_content
        all_content = "\n".join(f.get("content", "") for f in self.scan_result.get("files", []))
        signals = [
            r'application-\w+\.yaml', r'config\.\w+\.yaml',
            r'\w+\.env\.\w+', r'values-\w+\.yaml',
            r'configmap.*\w+env', r'ENVIRONMENT.*==', r'ENV.*==',
            r'if.*env.*==.*staging', r'if.*env.*==.*prod',
        ]
        return any(re.search(p, all_content + content, re.IGNORECASE) for p in signals)

    def _find_missing_environments(self, detected: List[EnvironmentDeployment]) -> List[str]:
        detected_tiers = {e.tier for e in detected}
        # Minimum recommended: staging + prod
        recommended = {EnvTier.STAGING, EnvTier.PROD}
        return [t.value for t in recommended if t not in detected_tiers]

    def _generate_findings(self, strategy, envs, has_gates,
                           has_parallel, has_env_config, missing):
        if not envs:
            self._add("NO_DEPLOYMENT_ENVIRONMENTS", "CRITICAL",
                "No deployment environments detected in pipeline config",
                "Define explicit deployment stages in your CI/CD: dev, staging, prod. "
                "Each should have its own config validation, health check, and rollback.")
            return

        if missing:
            self._add("MISSING_RECOMMENDED_ENVIRONMENTS", "HIGH",
                f"Missing recommended environments: {', '.join(missing)}",
                "Add at minimum a staging environment that mirrors production. "
                "Deploying AI-generated code directly to prod without a staging gate is extremely risky.")

        if not has_gates:
            self._add("NO_PROMOTION_GATES", "HIGH",
                "No deployment promotion gates detected — environments are not sequentially gated",
                "Add `needs: [deploy-staging]` in GitHub Actions or `when: on_success` in GitLab. "
                "Prod deployment must be blocked until staging passes all checks.")

        if not has_env_config:
            self._add("NO_ENV_SPECIFIC_CONFIG", "HIGH",
                "No environment-specific configuration differentiation detected",
                "Use values-staging.yaml / values-prod.yaml (Helm) or application-staging.yaml / "
                "application-prod.yaml (Spring). DB URLs, API endpoints, and feature flags must differ per env.")

        envs_without_health = [e.name for e in envs if not e.has_health_check]
        if envs_without_health:
            self._add("MISSING_POST_DEPLOY_HEALTH_CHECK", "HIGH",
                f"No post-deploy health checks in: {', '.join(envs_without_health)}",
                "After each deployment, poll /healthz/ready until it returns 200 (max 2 min). "
                "If it never becomes ready, trigger automatic rollback.")

        envs_without_rollback = [e.name for e in envs
                                  if not e.has_rollback and e.tier in
                                  (EnvTier.STAGING, EnvTier.PROD)]
        if envs_without_rollback:
            self._add("MISSING_AUTO_ROLLBACK", "CRITICAL",
                f"No automated rollback configured for: {', '.join(envs_without_rollback)}",
                "Implement: `helm rollback` on health check failure, or ArgoCD sync with auto-prune. "
                "Every production deployment MUST have a codified rollback path.")

        envs_without_smoke = [e.name for e in envs if not e.has_smoke_test]
        if envs_without_smoke:
            self._add("MISSING_SMOKE_TESTS", "MEDIUM",
                f"No post-deploy smoke tests in: {', '.join(envs_without_smoke)}",
                "Run a minimal smoke test suite after each deploy: hit critical API endpoints, "
                "verify DB connectivity, check key business flows. These run in < 2 min.")

        if strategy == DeployStrategy.UNKNOWN:
            self._add("NO_EXPLICIT_DEPLOY_STRATEGY", "MEDIUM",
                "No explicit deployment strategy defined (blue-green, canary, rolling)",
                "Define a deployment strategy. For production: blue-green (zero downtime) or "
                "canary (progressive traffic shift) are standard. Rolling is minimum viable.")

        prod_envs = [e for e in envs if e.tier == EnvTier.PROD]
        for p in prod_envs:
            if not p.has_approval_gate:
                self._add("NO_PROD_APPROVAL_GATE", "HIGH",
                    "Production deployment has no manual approval gate",
                    "Require at least one human approval before prod deploy. "
                    "GitHub: environment protection rules. GitLab: manual jobs. ArgoCD: sync window.")

    def _compute_score(self, strategy, envs, has_gates,
                       has_parallel, has_env_config) -> float:
        score = 0.0
        if envs: score += 15
        if len(envs) >= 2: score += 10  # at least staging + prod
        if len(envs) >= 3: score += 5   # bonus for 3+ envs
        if has_gates: score += 15
        if has_env_config: score += 15
        if strategy != DeployStrategy.UNKNOWN: score += 10

        # Per-environment capability scores
        for env in envs:
            env_score = 0
            if env.has_health_check: env_score += 3
            if env.has_smoke_test: env_score += 3
            if env.has_rollback: env_score += 4
            if env.has_approval_gate and env.tier == EnvTier.PROD: env_score += 5
            if env.has_config_validation: env_score += 3
            score += min(env_score, 8)  # cap per env to avoid gaming with many envs

        return min(100, round(score, 1))

    def _add(self, category: str, severity: str, message: str, fix: str):
        self.findings.append({
            "category": category, "severity": severity,
            "message": message, "fix": fix,
            "source": "DEPLOYMENT_PIPELINE"
        })

    def _verdict(self, score: float) -> str:
        if score >= 80: return "✅ MATURE DEPLOYMENT PIPELINE"
        if score >= 55: return "⚡ FUNCTIONAL — missing safety gates"
        if score >= 25: return "⚠️  RISKY — environments or rollback gaps"
        return "🚨 NO SAFE DEPLOYMENT PIPELINE"
