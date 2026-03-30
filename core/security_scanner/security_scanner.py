"""
security_scanner.py — Scans for security vulnerabilities introduced by AI code generation.

AI models generate code that is functionally correct in the happy path but
systematically insecure because:

1. AI optimizes for "works in the demo" not "safe in production"
2. AI embeds secrets, keys, and credentials from the prompt context
3. AI uses string formatting for SQL/shell commands (injection-prone)
4. AI skips authentication and authorization checks
5. AI uses insecure defaults (no SSL verify, no timeout, broad CORS)
6. AI over-trusts user input (no sanitization)

This scanner detects these patterns and produces a SECURITY RISK REPORT
separate from the maturity report — security is non-negotiable.
"""

import re
from typing import Dict, List


# ── Pattern definitions ────────────────────────────────────────────────────────

SECURITY_PATTERNS = [
    # Secrets / credentials
    {
        "id": "SEC001",
        "name": "HARDCODED_SECRET",
        "severity": "CRITICAL",
        "pattern": r'(?i)(api_key|secret_key|password|passwd|auth_token|access_token)\s*=\s*["\'][^"\']{6,}["\']',
        "message": "Hardcoded secret or credential",
        "cwe": "CWE-798",
        "fix": "Use os.environ.get('SECRET') or a secrets manager. Never hardcode credentials.",
        "owasp": "A07:2021 – Identification and Authentication Failures",
    },
    {
        "id": "SEC002",
        "name": "HARDCODED_API_KEY",
        "severity": "CRITICAL",
        "pattern": r'(?i)(sk_live_|sk_test_|rk_live_|pk_live_)[a-zA-Z0-9]{10,}',
        "message": "Hardcoded payment API key (Stripe pattern detected)",
        "cwe": "CWE-798",
        "fix": "Rotate this key immediately if pushed to git. Use environment variables.",
        "owasp": "A07:2021 – Identification and Authentication Failures",
    },
    {
        "id": "SEC003",
        "name": "HARDCODED_SENDGRID",
        "severity": "CRITICAL",
        "pattern": r'SG\.[a-zA-Z0-9_\-]{22,}\.[a-zA-Z0-9_\-]{43,}',
        "message": "Hardcoded SendGrid API key",
        "cwe": "CWE-798",
        "fix": "Rotate this key immediately. Use os.environ.get('SENDGRID_API_KEY').",
        "owasp": "A07:2021 – Identification and Authentication Failures",
    },

    # Injection
    {
        "id": "SEC004",
        "name": "SQL_INJECTION",
        "severity": "CRITICAL",
        "pattern": r'execute\s*\(\s*f["\']|execute\s*\(\s*["\'][^"\']*["\'\s]\+\s*\w+',
        "message": "SQL query built via string interpolation — SQL injection risk",
        "cwe": "CWE-89",
        "fix": "Use parameterized queries: cursor.execute('SELECT ... WHERE id=%s', (id,))",
        "owasp": "A03:2021 – Injection",
    },
    {
        "id": "SEC005",
        "name": "SHELL_INJECTION",
        "severity": "CRITICAL",
        "pattern": r'(os\.system|subprocess\.call|subprocess\.run)\s*\(\s*f["\']|shell\s*=\s*True',
        "message": "Shell command with dynamic input or shell=True — command injection risk",
        "cwe": "CWE-78",
        "fix": "Use subprocess.run(['cmd', arg], shell=False) with explicit argument list.",
        "owasp": "A03:2021 – Injection",
    },

    # Insecure defaults
    {
        "id": "SEC006",
        "name": "SSL_VERIFY_DISABLED",
        "severity": "HIGH",
        "pattern": r'verify\s*=\s*False',
        "message": "SSL verification disabled — man-in-the-middle attack risk",
        "cwe": "CWE-295",
        "fix": "Remove verify=False. If using self-signed certs, specify the CA bundle path instead.",
        "owasp": "A02:2021 – Cryptographic Failures",
    },
    {
        "id": "SEC007",
        "name": "NO_REQUEST_TIMEOUT",
        "severity": "MEDIUM",
        "pattern": r'requests\.(get|post|put|delete|patch)\s*\([^)]*\)(?!.*timeout)',
        "message": "HTTP request without timeout — DoS / resource exhaustion risk",
        "cwe": "CWE-400",
        "fix": "Add timeout: requests.get(url, timeout=30). Always set timeouts on external calls.",
        "owasp": "A05:2021 – Security Misconfiguration",
    },
    {
        "id": "SEC008",
        "name": "BROAD_CORS",
        "severity": "HIGH",
        "pattern": r'(?i)(cors|allow.?origin)\s*[=:]\s*["\'\*]|\*["\']',
        "message": "Wildcard CORS — allows any origin to call your API",
        "cwe": "CWE-942",
        "fix": "Specify allowed origins explicitly: CORS_ORIGINS = ['https://yourapp.com']",
        "owasp": "A05:2021 – Security Misconfiguration",
    },

    # Unsafe operations
    {
        "id": "SEC009",
        "name": "PICKLE_DESERIALIZATION",
        "severity": "HIGH",
        "pattern": r'pickle\.loads?\s*\(',
        "message": "pickle.load() on untrusted data allows arbitrary code execution",
        "cwe": "CWE-502",
        "fix": "Use JSON/msgpack for serialization. If pickle is required, only deserialize trusted data.",
        "owasp": "A08:2021 – Software and Data Integrity Failures",
    },
    {
        "id": "SEC010",
        "name": "YAML_LOAD_UNSAFE",
        "severity": "HIGH",
        "pattern": r'yaml\.load\s*\([^)]*\)(?!.*Loader)',
        "message": "yaml.load() without Loader — arbitrary code execution risk",
        "cwe": "CWE-502",
        "fix": "Use yaml.safe_load() instead of yaml.load().",
        "owasp": "A08:2021 – Software and Data Integrity Failures",
    },
    {
        "id": "SEC011",
        "name": "EVAL_USAGE",
        "severity": "CRITICAL",
        "pattern": r'\beval\s*\(',
        "message": "eval() with dynamic input — remote code execution risk",
        "cwe": "CWE-95",
        "fix": "Never use eval() on untrusted input. Use ast.literal_eval() for safe evaluation of literals.",
        "owasp": "A03:2021 – Injection",
    },

    # Authentication gaps
    {
        "id": "SEC012",
        "name": "DEBUG_MODE_ENABLED",
        "severity": "HIGH",
        "pattern": r'(?i)(debug\s*=\s*True|app\.run\s*\([^)]*debug\s*=\s*True)',
        "message": "Debug mode enabled — exposes stack traces and interactive debugger",
        "cwe": "CWE-94",
        "fix": "Set debug=False in production. Use FLASK_DEBUG=0 / DJANGO_DEBUG=False via env var.",
        "owasp": "A05:2021 – Security Misconfiguration",
    },
    {
        "id": "SEC013",
        "name": "MD5_SHA1_USAGE",
        "severity": "MEDIUM",
        "pattern": r'hashlib\.(md5|sha1)\s*\(',
        "message": "MD5/SHA1 used for hashing — cryptographically broken",
        "cwe": "CWE-327",
        "fix": "Use hashlib.sha256() or bcrypt/argon2 for passwords.",
        "owasp": "A02:2021 – Cryptographic Failures",
    },
    {
        "id": "SEC014",
        "name": "RANDOM_NOT_SECURE",
        "severity": "MEDIUM",
        "pattern": r'\brandom\.(random|randint|choice|randrange)\s*\(',
        "message": "random module used — not cryptographically secure",
        "cwe": "CWE-330",
        "fix": "Use secrets module for tokens/keys: secrets.token_urlsafe(), secrets.randbelow()",
        "owasp": "A02:2021 – Cryptographic Failures",
    },
]


class SecurityScanner:
    """
    Dedicated security scanner targeting AI code generation patterns.
    Produces a SECURITY REPORT with OWASP mapping and remediation guidance.
    """

    def __init__(self, scan_result: Dict):
        self.scan_result = scan_result
        self.findings: List[Dict] = []

    def scan(self) -> Dict:
        """Run all security checks. Returns structured security report."""
        for file_meta in self.scan_result.get("files", []):
            content = file_meta.get("content", "")
            path = file_meta["path"]
            lines = content.splitlines()

            for check in SECURITY_PATTERNS:
                pattern = re.compile(check["pattern"])
                for i, line in enumerate(lines, 1):
                    if pattern.search(line):
                        self.findings.append({
                            "id": check["id"],
                            "category": check["name"],
                            "severity": check["severity"],
                            "message": check["message"],
                            "file": path,
                            "line": i,
                            "code_snippet": line.strip()[:120],
                            "fix": check["fix"],
                            "cwe": check["cwe"],
                            "owasp": check["owasp"],
                        })

        return {
            "findings": self.findings,
            "summary": self._summary(),
            "security_score": self._security_score(),
            "critical_count": sum(1 for f in self.findings if f["severity"] == "CRITICAL"),
            "owasp_categories": self._owasp_breakdown(),
            "verdict": self._verdict(),
        }

    def _summary(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for f in self.findings:
            counts[f["severity"]] = counts.get(f["severity"], 0) + 1
        return counts

    def _security_score(self) -> float:
        """0–100 where 100 = no findings. CRITICAL findings have heavy penalty."""
        penalties = {"CRITICAL": 25, "HIGH": 10, "MEDIUM": 5, "LOW": 2}
        score = 100.0
        for f in self.findings:
            score -= penalties.get(f["severity"], 2)
        return max(0.0, round(score, 1))

    def _owasp_breakdown(self) -> Dict[str, int]:
        breakdown: Dict[str, int] = {}
        for f in self.findings:
            cat = f.get("owasp", "Unknown")
            breakdown[cat] = breakdown.get(cat, 0) + 1
        return breakdown

    def _verdict(self) -> str:
        critical = sum(1 for f in self.findings if f["severity"] == "CRITICAL")
        high = sum(1 for f in self.findings if f["severity"] == "HIGH")

        if critical > 0:
            return f"🚨 BLOCKED — {critical} CRITICAL security issue(s). Do not deploy."
        if high > 2:
            return f"⚠️  HIGH RISK — {high} high severity findings. Remediate before release."
        if self.findings:
            return "⚡ REVIEW REQUIRED — Security findings present. Address before next sprint."
        return "✅ CLEAN — No security patterns detected."
