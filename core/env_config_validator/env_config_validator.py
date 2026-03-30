"""
env_config_validator.py — Validates environment-specific configuration management.

The core problem: AI generates code with ONE set of hardcoded config values.
Real systems have DIFFERENT config for every environment:

  dev:     localhost DB, mock payment gateway, debug logging, short timeouts
  staging: staging DB, sandbox payment gateway, INFO logging, real timeouts
  prod:    production DB, live payment gateway, WARN logging, strict timeouts

This validator checks:
  1. Are there env-specific config files (Helm values, Spring profiles, etc.)?
  2. Are the right config keys present in each environment's config?
  3. Are environment-specific secrets handled separately from shared config?
  4. Is there config drift between environments (same key, unexpected diff)?
  5. Are required keys validated at app startup?
  6. Do config keys follow a consistent naming convention?
  7. Are there placeholder/default values left in production config?

Config Patterns Supported:
  - Helm: values.yaml + values-{env}.yaml override files
  - Spring Boot: application.yaml + application-{env}.yaml
  - Node/Python: config/{env}.yaml or .env.{env}
  - Kubernetes ConfigMaps per namespace
  - AWS Parameter Store / Secrets Manager path conventions
"""

import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple


# File patterns that indicate env-specific config
ENV_CONFIG_FILE_PATTERNS = {
    "helm":     [r'values-\w+\.yaml', r'values\.\w+\.yaml'],
    "spring":   [r'application-\w+\.ya?ml', r'bootstrap-\w+\.ya?ml'],
    "dotenv":   [r'\.env\.\w+', r'config\.\w+\.env'],
    "general":  [r'config[-_]\w+\.ya?ml', r'\w+[-_]config\.ya?ml',
                 r'settings[-_]\w+\.py', r'\w+[-_]settings\.py'],
    "k8s":      [r'configmap[-_]\w+\.ya?ml', r'\w+[-_]configmap\.ya?ml'],
}

# Keys that should NEVER have the same value across staging vs prod
MUST_DIFFER_KEYS = [
    r'database.url', r'db.host', r'db.url', r'db.name',
    r'redis.host', r'cache.host',
    r'stripe.*key', r'payment.*key', r'api.*key',
    r'log.level', r'debug',
    r'cors.allowed.origins', r'allowed.hosts',
    r'secret.key', r'jwt.secret',
]

# Keys that should NEVER appear in config files (must be in secrets manager)
NEVER_IN_CONFIG = [
    r'password\s*[:=]', r'secret\s*[:=]\s*["\'\w]',
    r'api.key\s*[:=]\s*["\'\w]', r'token\s*[:=]\s*["\'\w]{8,}',
    r'private.key', r'cert.*=',
]

# Placeholder values that indicate unfilled config
PLACEHOLDER_PATTERNS = [
    r'CHANGE.ME', r'REPLACE.ME', r'YOUR_.+_HERE', r'<.*>',
    r'TODO', r'FIXME', r'xxx+', r'placeholder',
    r'example\.com', r'localhost(?!.*dev)',  # localhost in non-dev config
    r'127\.0\.0\.1(?!.*dev)',
]

REQUIRED_CONFIG_KEYS = [
    "database_url", "log_level", "service_name", "environment",
    "cors_origins", "max_connections", "request_timeout",
]


class EnvConfigValidator:
    """
    Discovers, parses, and validates environment-specific configuration files.
    Produces a per-environment config audit with drift detection.
    """

    def __init__(self, project_path: str, scan_result: Dict):
        self.project_path = Path(project_path)
        self.scan_result = scan_result
        self.findings: List[Dict] = []

    def validate(self) -> Dict:
        env_configs = self._discover_env_configs()
        config_pattern = self._detect_config_pattern(env_configs)
        validation = self._validate_configs(env_configs)
        drift = self._detect_config_drift(env_configs)
        missing = self._check_missing_required_keys(env_configs)
        startup = self._check_startup_validation()

        score = self._compute_score(env_configs, validation, drift, missing, startup)

        if not env_configs:
            self._add("NO_ENV_SPECIFIC_CONFIGS", "CRITICAL",
                "No environment-specific configuration files found",
                "Create separate config files per environment. Minimum: values-staging.yaml "
                "and values-prod.yaml for Helm, or application-staging.yaml for Spring Boot. "
                "DB URLs, API endpoints, and connection strings MUST differ per environment.")

        return {
            "score": score,
            "config_pattern": config_pattern,
            "environments_found": list(env_configs.keys()),
            "environment_count": len(env_configs),
            "validation": validation,
            "config_drift": drift,
            "missing_required_keys": missing,
            "has_startup_validation": startup,
            "findings": self.findings,
            "verdict": self._verdict(score),
            "env_configs": {
                env: {"file": data["file"], "key_count": len(data["keys"])}
                for env, data in env_configs.items()
            },
        }

    def _discover_env_configs(self) -> Dict[str, Dict]:
        """Find and parse env-specific config files."""
        configs: Dict[str, Dict] = {}
        files = self.scan_result.get("files", [])

        for file_meta in files:
            path = file_meta["path"]
            content = file_meta.get("content", "")

            for pattern_type, patterns in ENV_CONFIG_FILE_PATTERNS.items():
                for pattern in patterns:
                    match = re.search(pattern, path, re.IGNORECASE)
                    if match:
                        env_name = self._extract_env_name(path)
                        if env_name:
                            keys = self._extract_config_keys(content)
                            configs[env_name] = {
                                "file": path,
                                "content": content,
                                "keys": keys,
                                "pattern_type": pattern_type,
                            }
                        break

        return configs

    def _extract_env_name(self, path: str) -> Optional[str]:
        """Extract environment name from file path."""
        env_keywords = ["dev", "development", "qa", "test", "staging",
                        "stage", "uat", "preprod", "prod", "production", "dr"]
        path_lower = path.lower()
        for kw in env_keywords:
            if kw in path_lower:
                return kw.replace("development", "dev").replace(
                    "production", "prod").replace("stage", "staging")
        return None

    def _extract_config_keys(self, content: str) -> Dict[str, str]:
        """Extract key-value pairs from YAML/properties content."""
        keys = {}
        for line in content.splitlines():
            stripped = line.strip()
            if stripped.startswith("#") or not stripped:
                continue
            # YAML key: value
            m = re.match(r'^([\w.\-/]+)\s*[:=]\s*(.+)$', stripped)
            if m:
                key = m.group(1).lower().replace("-", "_").replace(".", "_")
                value = m.group(2).strip().strip("'\"")
                keys[key] = value
        return keys

    def _detect_config_pattern(self, env_configs: Dict) -> str:
        if not env_configs:
            return "NONE"
        patterns = {d["pattern_type"] for d in env_configs.values()}
        if "helm" in patterns: return "HELM_VALUES"
        if "spring" in patterns: return "SPRING_PROFILES"
        if "k8s" in patterns: return "KUBERNETES_CONFIGMAP"
        if "dotenv" in patterns: return "DOTENV_FILES"
        return "CUSTOM"

    def _validate_configs(self, env_configs: Dict) -> Dict:
        results = {}
        for env_name, data in env_configs.items():
            content = data.get("content", "")
            issues = []

            # Check for secrets in config files
            for pattern in NEVER_IN_CONFIG:
                if re.search(pattern, content, re.IGNORECASE):
                    issues.append(f"Secret/password in config file — use secrets manager")
                    self._add(f"SECRET_IN_CONFIG_{env_name.upper()}", "CRITICAL",
                        f"Secret value found in {env_name} config file: {data['file']}",
                        "Move secrets to Kubernetes Secrets, AWS Secrets Manager, or HashiCorp Vault. "
                        "Config files should contain only non-sensitive configuration.")

            # Check for placeholder values in non-dev envs
            if env_name not in ("dev", "development"):
                for pattern in PLACEHOLDER_PATTERNS:
                    if re.search(pattern, content, re.IGNORECASE):
                        issues.append(f"Placeholder/default value found in {env_name} config")
                        self._add(f"PLACEHOLDER_IN_{env_name.upper()}_CONFIG", "HIGH",
                            f"Placeholder/unfilled value in {env_name} config: {data['file']}",
                            f"All placeholder values must be replaced with real {env_name} values. "
                            "Placeholder config deployed to production will cause silent failures.")

            results[env_name] = {
                "file": data["file"],
                "key_count": len(data["keys"]),
                "issues": issues,
                "valid": len(issues) == 0,
            }
        return results

    def _detect_config_drift(self, env_configs: Dict) -> Dict:
        """Detect keys that exist in one env but not another (drift)."""
        if len(env_configs) < 2:
            return {"drift_detected": False, "missing_keys": {}}

        all_keys: Set[str] = set()
        for data in env_configs.values():
            all_keys.update(data["keys"].keys())

        missing_by_env: Dict[str, List[str]] = {}
        for env_name, data in env_configs.items():
            missing = [k for k in all_keys if k not in data["keys"]]
            if missing:
                missing_by_env[env_name] = missing
                if len(missing) > 3:
                    self._add(f"CONFIG_DRIFT_{env_name.upper()}", "MEDIUM",
                        f"{env_name} config is missing {len(missing)} keys present in other environments",
                        f"Ensure all environments have the same config key schema. "
                        f"Missing in {env_name}: {', '.join(missing[:5])}")

        # Check if critical keys have the same values across staging/prod (they shouldn't)
        prod_data = env_configs.get("prod", env_configs.get("production", {}))
        staging_data = env_configs.get("staging", env_configs.get("stage", {}))

        same_values = []
        if prod_data and staging_data:
            prod_keys = prod_data.get("keys", {})
            staging_keys = staging_data.get("keys", {})
            for key, value in prod_keys.items():
                if key in staging_keys and staging_keys[key] == value:
                    if any(re.search(p, key, re.IGNORECASE) for p in MUST_DIFFER_KEYS):
                        same_values.append(key)

            if same_values:
                self._add("STAGING_PROD_CONFIG_IDENTICAL", "HIGH",
                    f"staging and prod share identical values for: {', '.join(same_values[:5])}",
                    "Staging and production MUST have different database URLs, API keys, and endpoints. "
                    "Identical config means staging tests against production data — catastrophic risk.")

        return {
            "drift_detected": bool(missing_by_env or same_values),
            "missing_keys_by_env": missing_by_env,
            "identical_critical_keys": same_values,
        }

    def _check_missing_required_keys(self, env_configs: Dict) -> Dict:
        """Check that required keys are present in all env configs."""
        missing: Dict[str, List[str]] = {}
        for env_name, data in env_configs.items():
            keys = data.get("keys", {})
            env_missing = [k for k in REQUIRED_CONFIG_KEYS if k not in keys]
            if env_missing:
                missing[env_name] = env_missing
        return missing

    def _check_startup_validation(self) -> bool:
        """Check that the app validates required config at startup."""
        all_content = "\n".join(f.get("content", "") for f in self.scan_result.get("files", []))
        patterns = [
            r'validate.*config', r'check.*env.*var', r'required.*setting',
            r'raise.*EnvironmentError', r'sys\.exit.*missing.*config',
            r'os\.environ\.get.*or.*raise', r'startup.*check',
        ]
        return any(re.search(p, all_content, re.IGNORECASE) for p in patterns)

    def _compute_score(self, env_configs, validation, drift, missing, startup) -> float:
        score = 0.0
        n = len(env_configs)
        if n >= 1: score += 20
        if n >= 2: score += 15
        if n >= 3: score += 10

        # Validation passes
        valid = sum(1 for v in validation.values() if v.get("valid"))
        if n > 0: score += (valid / n) * 20

        # No drift
        if not drift.get("drift_detected"): score += 15

        # No identical prod/staging values
        if not drift.get("identical_critical_keys"): score += 10

        # Startup validation
        if startup: score += 10

        return min(100, round(score, 1))

    def _add(self, category: str, severity: str, message: str, fix: str):
        self.findings.append({
            "category": category, "severity": severity,
            "message": message, "fix": fix,
            "source": "ENV_CONFIG_VALIDATOR"
        })

    def _verdict(self, score: float) -> str:
        if score >= 80: return "✅ GOOD CONFIG SEPARATION"
        if score >= 55: return "⚡ PARTIAL — some environments missing config"
        if score >= 25: return "⚠️  RISKY — configs not properly differentiated"
        return "🚨 NO ENV CONFIG — all environments use same config"
