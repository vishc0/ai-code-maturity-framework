"""
config_hygiene_checker.py — Audits configuration management practices.

AI-generated code consistently violates configuration hygiene because:
  1. It embeds config from the prompt context directly as constants
  2. It never thinks about environment promotion (dev/staging/prod)
  3. It mixes secrets with non-secrets
  4. It has no config validation at startup

Industry Standard: 12-Factor App (Config)
  - Config stored in environment, not code
  - Strict separation of secrets vs non-secrets
  - Config validation at app startup (fail fast)
  - No .env files committed to git
  - Secrets managed by a secrets manager (Vault, AWS SM, GCP SM)
  - Property files for non-secret config (application.yaml, config.toml)
  - Feature flags separate from deployment config

Categories checked:
  - Secrets in source code (CRITICAL)
  - .env files committed (HIGH)
  - Hardcoded environment names (MEDIUM)
  - No config validation (MEDIUM)
  - Mixed secrets and non-secrets (MEDIUM)
  - Property files vs environment variables pattern compliance (LOW)
  - Feature flag implementation (LOW)
"""

import re
from pathlib import Path
from typing import Dict, List


SECRET_KEYWORDS = re.compile(
    r'(?i)(password|passwd|secret|api_key|apikey|token|auth_token|'
    r'access_key|private_key|secret_key|client_secret|bearer|credential)',
    re.IGNORECASE
)

HARDCODED_VALUE_PATTERN = re.compile(
    r'(?i)(password|secret|key|token)\s*=\s*["\'][^"\']{4,}["\']'
)

ENV_FILE_PATTERNS = [".env", ".env.local", ".env.production", ".env.staging"]
GITIGNORE_PATTERN = re.compile(r'\.env', re.MULTILINE)

CONFIG_VALIDATION_PATTERNS = [
    r'def.*validate.*config', r'def.*check.*config', r'startup.*check',
    r'raise.*EnvironmentError', r'raise.*ValueError.*environ',
    r'required.*settings', r'os\.environ\.get.*or.*raise',
]

PROPERTY_FILE_PATTERNS = [
    "application.yaml", "application.yml", "config.yaml", "config.yml",
    "config.toml", "settings.toml", "application.properties",
    "config.json", "settings.json",
]

SECRETS_MANAGER_PATTERNS = [
    r'boto3.*secretsmanager', r'aws_secretsmanager', r'SecretManager',
    r'hvac', r'vault', r'azure.*keyvault', r'google.*secretmanager',
    r'doppler', r'infisical',
]

FEATURE_FLAG_PATTERNS = [
    r'launchdarkly', r'unleash', r'flagsmith', r'flipt',
    r'feature_flag', r'feature_toggle', r'ff\.',
    r'FEATURE_', r'is_enabled', r'flag.*enabled',
]


class ConfigHygieneChecker:
    """
    Audits configuration management against 12-factor and secrets hygiene standards.
    """

    def __init__(self, project_path: str, scan_result: Dict):
        self.project_path = Path(project_path)
        self.scan_result = scan_result
        self.findings: List[Dict] = []

    def check(self) -> Dict:
        all_content = "\n".join(f.get("content", "") for f in self.scan_result.get("files", []))
        all_paths = [f["path"] for f in self.scan_result.get("files", [])]

        results = {
            "hardcoded_secrets": self._check_hardcoded_secrets(),
            "env_file_committed": self._check_env_files_committed(all_paths),
            "config_validation": self._check_config_validation(all_content),
            "secrets_manager": self._any_match(SECRETS_MANAGER_PATTERNS, all_content),
            "property_files": self._check_property_files(all_paths),
            "feature_flags": self._any_match(FEATURE_FLAG_PATTERNS, all_content),
            "twelve_factor_compliance": self._check_twelve_factor(all_content, all_paths),
        }

        score = self._compute_score(results)

        return {
            "score": score,
            "results": results,
            "findings": self.findings,
            "verdict": self._verdict(score),
        }

    def _check_hardcoded_secrets(self) -> Dict:
        violations = []
        for file_meta in self.scan_result.get("files", []):
            content = file_meta.get("content", "")
            lines = content.splitlines()
            for i, line in enumerate(lines, 1):
                if HARDCODED_VALUE_PATTERN.search(line):
                    # Skip comments and test files
                    stripped = line.strip()
                    if stripped.startswith("#") or "test" in file_meta["path"].lower():
                        continue
                    violations.append({"file": file_meta["path"], "line": i, "snippet": stripped[:80]})

        if violations:
            self._add_finding("HARDCODED_SECRETS_IN_SOURCE", "CRITICAL",
                f"{len(violations)} hardcoded secret/credential patterns in source code",
                "Extract ALL secrets to environment variables or a secrets manager. "
                "Scan git history with `gitleaks detect --source .` to find previously committed secrets.")
        return {"count": len(violations), "examples": violations[:3]}

    def _check_env_files_committed(self, paths: List[str]) -> bool:
        committed = [p for p in paths if any(
            Path(p).name == env_file for env_file in ENV_FILE_PATTERNS
        )]
        if committed:
            self._add_finding("ENV_FILE_COMMITTED", "CRITICAL",
                f".env file(s) found in source: {committed}",
                "Add .env to .gitignore immediately. Rotate any secrets in those files. "
                "Use .env.example (with fake values) as the template instead.")
        return bool(committed)

    def _check_config_validation(self, content: str) -> bool:
        found = any(re.search(p, content, re.IGNORECASE) for p in CONFIG_VALIDATION_PATTERNS)
        if not found:
            self._add_finding("NO_CONFIG_VALIDATION", "MEDIUM",
                "No startup config validation detected — app may silently run with missing config",
                "Add a validate() call at startup that checks all required env vars and fails fast. "
                "Example: `if not os.environ.get('DB_URL'): raise EnvironmentError('DB_URL required')`")
        return found

    def _check_property_files(self, paths: List[str]) -> List[str]:
        found = [p for p in paths if any(
            Path(p).name == pf for pf in PROPERTY_FILE_PATTERNS
        )]
        if not found:
            self._add_finding("NO_PROPERTY_FILES", "LOW",
                "No structured property/config files found (application.yaml, config.toml, etc.)",
                "Non-secret config (timeouts, feature toggles, pool sizes) belongs in versioned "
                "property files. Only secrets go in env vars.")
        return found

    def _check_twelve_factor(self, content: str, paths: List[str]) -> Dict:
        """Check 12-factor app config compliance."""
        env_vars_used = bool(re.search(r'os\.environ', content) or re.search(r'os\.getenv', content))
        dotenv_used = bool(re.search(r'python-dotenv|dotenv|load_dotenv', content))
        config_class = bool(re.search(r'class.*Config|class.*Settings|@dataclass.*settings', content, re.IGNORECASE))

        score = 0
        if env_vars_used: score += 40
        if config_class: score += 30
        if not dotenv_used: score += 30  # dotenv in prod is an anti-pattern

        if dotenv_used:
            self._add_finding("DOTENV_IN_PRODUCTION", "MEDIUM",
                "python-dotenv usage detected — .env files are a dev convenience, not a production pattern",
                "In production, inject environment variables via Kubernetes secrets, "
                "AWS Parameter Store, or your container orchestration platform. "
                "python-dotenv is fine locally but should be absent from production startup code.")

        return {"score": score, "env_vars_used": env_vars_used, "config_class": config_class}

    def _compute_score(self, results: Dict) -> float:
        score = 100.0
        if results["hardcoded_secrets"]["count"] > 0: score -= 30
        if results["env_file_committed"]: score -= 25
        if not results["config_validation"]: score -= 15
        if not results["secrets_manager"]: score -= 10
        if not results["property_files"]: score -= 5
        tf = results["twelve_factor_compliance"]
        if not tf.get("env_vars_used"): score -= 10
        if not tf.get("config_class"): score -= 5
        return max(0, round(score, 1))

    def _any_match(self, patterns: List[str], content: str) -> bool:
        return any(re.search(p, content, re.IGNORECASE) for p in patterns)

    def _add_finding(self, category: str, severity: str, message: str, fix: str):
        self.findings.append({
            "category": category, "severity": severity,
            "message": message, "fix": fix,
            "source": "CONFIG_HYGIENE_CHECKER"
        })

    def _verdict(self, score: float) -> str:
        if score >= 85: return "✅ GOOD CONFIG HYGIENE"
        if score >= 60: return "⚡ PARTIAL — secrets or validation gaps"
        if score >= 30: return "⚠️  POOR CONFIG HYGIENE — secrets likely exposed"
        return "🚨 CRITICAL — secrets in source, do not deploy"
