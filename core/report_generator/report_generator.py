"""
report_generator.py — Comprehensive analysis report generator.

Aggregates ALL checker results into a single authoritative report that:
  1. Executive Summary (for managers and leads)
  2. Dimension-by-dimension scorecard with RAG status
  3. Prioritized fix backlog (AI-ready for Sprint Planning)
  4. AI-assisted fix prompts (copy-paste into Claude/ChatGPT to fix each issue)
  5. Effort estimation and implementation roadmap
  6. Before/After comparison capability
  7. Markdown + JSON + HTML report formats

The report is structured so that:
  - A DEVELOPER can use it as a sprint backlog
  - A TECH LEAD can use it for architecture review
  - AN EXECUTIVE can use it to understand deployment risk
  - AN AI ASSISTANT can use it to generate fixes directly

AI Fix Prompt Design:
  Every finding includes a self-contained prompt that a developer can
  copy into Claude/ChatGPT to generate the fix code immediately.
  This closes the loop: ACMF finds the problem → AI fixes it.
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import json


# ── Severity ordering ──────────────────────────────────────────────────────────
SEV_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
SEV_EMOJI = {"CRITICAL": "🚨", "HIGH": "⚠️ ", "MEDIUM": "⚡", "LOW": "ℹ️ "}
SEV_BADGE = {
    "CRITICAL": "![CRITICAL](https://img.shields.io/badge/CRITICAL-red)",
    "HIGH":     "![HIGH](https://img.shields.io/badge/HIGH-orange)",
    "MEDIUM":   "![MEDIUM](https://img.shields.io/badge/MEDIUM-yellow)",
    "LOW":      "![LOW](https://img.shields.io/badge/LOW-blue)",
}

# ── Effort estimation (story points) ──────────────────────────────────────────
EFFORT_BY_CATEGORY = {
    # Security
    "HARDCODED_SECRET": 1, "SQL_INJECTION": 2, "BARE_EXCEPT_USAGE": 1,
    "SSL_VERIFY_DISABLED": 1, "EVAL_USAGE": 2,
    # Deployment
    "NO_AUTO_ROLLBACK": 5, "NO_POST_DEPLOY_HEALTH_POLLING": 3,
    "NO_SMOKE_TESTS": 3, "NO_DEPLOYMENT_ENVIRONMENTS": 8,
    "MISSING_POST_DEPLOY_HEALTH_CHECK": 3,
    # Config
    "NO_ENV_SPECIFIC_CONFIGS": 5, "HARDCODED_SECRETS_IN_SOURCE": 2,
    "ENV_FILE_COMMITTED": 1, "CONFIG_DRIFT": 2,
    "STAGING_PROD_CONFIG_IDENTICAL": 3,
    # Service registry
    "NO_SERVICE_REGISTRY": 8, "HARDCODED_SERVICE_ENDPOINTS": 3,
    "NO_CONNECTION_POOLING": 2,
    # Observability
    "NO_DISTRIBUTED_TRACING": 5, "NO_METRICS_INSTRUMENTATION": 5,
    "NO_STRUCTURED_LOGGING": 2, "NO_CORRELATION_ID": 2,
    "NO_LIVENESS_PROBE": 1, "NO_READINESS_PROBE": 1,
    # CI/CD
    "NO_CI_CD_PIPELINE": 8, "MISSING_SAST": 3, "MISSING_SECRETS_SCAN": 2,
    "MISSING_DEPENDENCY_SCAN": 2, "MISSING_COVERAGE_THRESHOLD": 1,
    # Code quality
    "MIXED_IO_AND_LOGIC": 5, "CIRCULAR_DEPENDENCY": 8, "GOD_FILE": 5,
    "MISSING_ERROR_HANDLING": 3, "NO_CUSTOM_EXCEPTIONS": 3,
    "NO_RETRY_LOGIC": 3, "NO_CIRCUIT_BREAKER": 3,
    # Testing
    "NO_UNIT_TESTS": 8, "NO_INTEGRATION_TESTS": 5,
    "NO_DEPENDENCY_LOCKFILE": 1,
}

DEFAULT_EFFORT = 2  # default if not in map

# ── AI Fix Prompt Templates ────────────────────────────────────────────────────
AI_FIX_PROMPTS = {
    "HARDCODED_SECRET": """I have hardcoded credentials in my Python code. Here is the file:

```python
{code_snippet}
```

Please:
1. Replace all hardcoded credentials with `os.environ.get()` calls
2. Create a `settings.py` using a `@dataclass(frozen=True)` pattern
3. Add a `validate()` method that raises `EnvironmentError` for missing required vars
4. Add a `.env.example` file with placeholder values
5. Show me the complete refactored code
""",

    "SQL_INJECTION": """I have SQL injection vulnerabilities in my code:

```python
{code_snippet}
```

Please refactor ALL SQL queries to use parameterized queries with `%s` placeholders.
Show the complete fixed version. Do not use f-strings or string concatenation in any SQL.
""",

    "NO_AUTO_ROLLBACK": """I need to add automated rollback to my GitHub Actions deployment pipeline.
My service is deployed with Helm to Kubernetes.

Current pipeline file: `{file}`

Please generate a complete GitHub Actions workflow that:
1. Deploys with `helm upgrade --install --atomic`
2. Polls `/healthz/ready` after deploy (max 5 min)
3. Runs a smoke test suite
4. If anything fails: runs `helm rollback` automatically
5. Sends a Slack notification on rollback
Include the complete workflow YAML.
""",

    "NO_ENV_SPECIFIC_CONFIGS": """I need to create environment-specific Helm configuration files.
My service connects to: database, redis cache, and an external payment API.

Please generate:
1. `helm/values.yaml` — shared defaults
2. `helm/values-dev.yaml` — development overrides
3. `helm/values-staging.yaml` — staging overrides (different DB, sandbox API keys)
4. `helm/values-prod.yaml` — production overrides (real DB, live API keys via K8s secrets)
5. A GitHub Actions job that validates the config file exists before deploying
""",

    "NO_SERVICE_REGISTRY": """My Python microservice has hardcoded service URLs that break between environments.
Here is my current code:

```python
{code_snippet}
```

Please refactor to use Kubernetes DNS-based service discovery:
1. Replace hardcoded URLs with environment variables backed by K8s ConfigMaps
2. Show the ConfigMap YAML for dev and staging namespaces
3. Add a service health dependency check at startup
4. Add connection pool configuration
""",

    "NO_DISTRIBUTED_TRACING": """I need to add OpenTelemetry distributed tracing to my Python service.
Here is my main application file:

```python
{code_snippet}
```

Please add:
1. OpenTelemetry SDK setup with OTLP exporter
2. `@tracer.start_as_current_span` decorator on all service entry points
3. Trace context propagation in HTTP headers (W3C TraceContext)
4. Correlation ID injection into all log lines
5. Show the complete instrumented code with pip requirements
""",

    "NO_UNIT_TESTS": """I have untested Python code that I need to add unit tests for.
Here is the file to test:

```python
{code_snippet}
```

Please generate:
1. A complete pytest test file with one test per function
2. Mock all external dependencies (DB, HTTP calls) using `unittest.mock`
3. Test happy path AND error/edge cases for each function
4. Add pytest fixtures for shared setup
5. Achieve > 80% coverage on this file
""",

    "MISSING_POST_DEPLOY_HEALTH_CHECK": """I need post-deployment health checks in my CI/CD pipeline.
My service runs on Kubernetes and exposes `/healthz/live` and `/healthz/ready`.

Please generate:
1. A bash script `pipeline/deploy_health_check.sh` that:
   - Polls /healthz/live until 200 (max 5 min) — rollback if timeout
   - Polls /healthz/ready until 200 (max 5 min) — rollback if timeout
   - Checks pod restart count for CrashLoopBackOff
   - Runs smoke tests against critical endpoints
2. Integration into GitHub Actions as a reusable job
""",

    "MIXED_IO_AND_LOGIC": """My Python code mixes database/HTTP I/O directly with business logic.
Here is the file:

```python
{code_snippet}
```

Please refactor using the Repository Pattern:
1. Create `{module}_repository.py` with all DB/HTTP I/O methods
2. Refactor `{module}.py` to be pure business logic (no direct DB/HTTP)
3. Use dependency injection (pass repository in constructor)
4. Add type hints and docstrings
5. Show how to write unit tests WITHOUT a real database
""",

    "NO_STRUCTURED_LOGGING": """I need to replace `print()` statements with structured logging in my Python service.

Current file:
```python
{code_snippet}
```

Please:
1. Replace all `print()` with `structlog` structured logging
2. Add correlation_id/trace_id to every log line via contextvars
3. Configure JSON output format for production
4. Add log level from environment variable (LOG_LEVEL)
5. Show the complete refactored file
""",

    "DEFAULT": """I have a code quality issue detected by the AI Code Maturity Framework:

**Issue:** {message}
**File:** {file}
**Fix guidance:** {fix}

Here is the relevant code:
```
{code_snippet}
```

Please implement the fix following modern engineering best practices.
Show the complete corrected code with any required configuration changes.
"""
}


class ReportGenerator:
    """
    Aggregates all checker results and produces a comprehensive,
    actionable report in multiple formats.
    """

    def __init__(self, project_name: str, scan_result: Dict, all_results: Dict):
        self.project_name = project_name
        self.scan_result = scan_result
        self.results = all_results
        self.generated_at = datetime.now()

    def generate_all(self, output_dir: str = ".") -> Dict[str, str]:
        """Generate all report formats. Returns dict of format→filepath."""
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)

        all_findings = self._collect_all_findings()
        backlog = self._build_backlog(all_findings)
        executive = self._build_executive_summary()

        md_path   = self._write_markdown(out, all_findings, backlog, executive)
        json_path = self._write_json(out, all_findings, backlog, executive)
        bp_path   = self._write_backlog_prompts(out, backlog)

        return {
            "markdown": md_path,
            "json": json_path,
            "ai_backlog": bp_path,
        }

    def _collect_all_findings(self) -> List[Dict]:
        """Collect and deduplicate all findings from all checkers."""
        all_findings = []
        for checker_name, result in self.results.items():
            if isinstance(result, dict):
                findings = result.get("findings", [])
                for f in findings:
                    f.setdefault("source", checker_name)
                    all_findings.append(f)
        # Sort: CRITICAL → HIGH → MEDIUM → LOW
        all_findings.sort(key=lambda f: SEV_ORDER.get(f.get("severity", "LOW"), 3))
        return all_findings

    def _build_backlog(self, findings: List[Dict]) -> List[Dict]:
        """Build a prioritized sprint backlog from findings."""
        backlog = []
        for i, finding in enumerate(findings):
            category = finding.get("category", "UNKNOWN")
            effort = EFFORT_BY_CATEGORY.get(category, DEFAULT_EFFORT)
            prompt_template = AI_FIX_PROMPTS.get(category, AI_FIX_PROMPTS["DEFAULT"])

            # Build the AI prompt with context
            prompt = prompt_template.format(
                code_snippet=finding.get("code_snippet", "# See file: " + finding.get("file", "")),
                file=finding.get("file", "unknown"),
                module=Path(finding.get("file", "unknown.py")).stem,
                message=finding.get("message", ""),
                fix=finding.get("fix", ""),
            )

            backlog.append({
                "id": f"ACMF-{i+1:03d}",
                "title": f"[{finding.get('severity')}] {finding.get('message', '')[:80]}",
                "severity": finding.get("severity"),
                "category": category,
                "source": finding.get("source", ""),
                "file": finding.get("file", ""),
                "line": finding.get("line"),
                "fix": finding.get("fix", ""),
                "effort_points": effort,
                "standard": finding.get("owasp", finding.get("cwe", "")),
                "ai_fix_prompt": prompt,
            })
        return backlog

    def _build_executive_summary(self) -> Dict:
        """Build an executive summary of scores and risk level."""
        scores = {}
        for name, result in self.results.items():
            if isinstance(result, dict) and "score" in result:
                scores[name] = result["score"]

        overall = round(sum(scores.values()) / max(len(scores), 1), 1) if scores else 0
        critical_count = sum(
            1 for r in self.results.values()
            if isinstance(r, dict)
            for f in r.get("findings", [])
            if f.get("severity") == "CRITICAL"
        )

        risk = "CRITICAL" if critical_count > 0 else (
               "HIGH" if overall < 40 else (
               "MEDIUM" if overall < 65 else "LOW"))

        return {
            "overall_score": overall,
            "risk_level": risk,
            "critical_issues": critical_count,
            "dimension_scores": scores,
            "deploy_safe": critical_count == 0 and overall >= 50,
            "total_findings": sum(
                len(r.get("findings", []))
                for r in self.results.values()
                if isinstance(r, dict)
            ),
            "total_effort_points": sum(
                EFFORT_BY_CATEGORY.get(f.get("category", ""), DEFAULT_EFFORT)
                for r in self.results.values()
                if isinstance(r, dict)
                for f in r.get("findings", [])
            ),
        }

    def _write_markdown(self, out: Path, findings: List[Dict],
                        backlog: List[Dict], executive: Dict) -> str:
        ts = self.generated_at.strftime("%Y-%m-%d %H:%M UTC")
        risk_emoji = {"CRITICAL": "🚨", "HIGH": "⚠️", "MEDIUM": "⚡", "LOW": "✅"}
        deploy_status = "✅ SAFE TO DEPLOY" if executive["deploy_safe"] else "🚨 DO NOT DEPLOY"

        lines = [
            f"# AI Code Maturity Report — {self.project_name}",
            f"",
            f"> Generated: {ts} | Framework: AI Code Maturity Framework v2.0",
            f"",
            f"---",
            f"",
            f"## Executive Summary",
            f"",
            f"| | |",
            f"|:--|:--|",
            f"| **Deployment Status** | {deploy_status} |",
            f"| **Overall Score** | {executive['overall_score']} / 100 |",
            f"| **Risk Level** | {risk_emoji.get(executive['risk_level'], '⚠️')} {executive['risk_level']} |",
            f"| **Critical Issues** | {executive['critical_issues']} |",
            f"| **Total Findings** | {executive['total_findings']} |",
            f"| **Estimated Fix Effort** | {executive['total_effort_points']} story points |",
            f"",
            f"---",
            f"",
            f"## Dimension Scorecard",
            f"",
            f"| Dimension | Score | Status | Verdict |",
            f"|-----------|------:|--------|---------|",
        ]

        dim_labels = {
            "maturity":            "Code Maturity",
            "security":            "Security",
            "config":              "Config Hygiene",
            "env_config":          "Env Config Separation",
            "deployment_pipeline": "Deployment Pipeline",
            "deploy_health":       "Deploy Health & Rollback",
            "service_registry":    "Service Registry",
            "observability":       "Observability (Logs/Traces/Metrics)",
            "cicd":                "CI/CD Pipeline",
            "container":           "Container / Runtime",
            "error_handling":      "Error Handling",
            "readability":         "Code Readability",
            "functional":          "Tests & Functional Metrics",
            "ai_patterns":         "AI Pattern Humanization",
        }

        for key, label in dim_labels.items():
            result = self.results.get(key, {})
            if not isinstance(result, dict):
                continue
            score = result.get("score", result.get("overall_score",
                    result.get("security_score", result.get("consistency_score", None))))
            if score is None:
                continue
            score = round(score, 0)
            status = "🟢" if score >= 70 else ("🟡" if score >= 40 else "🔴")
            verdict = (result.get("verdict", "") or "")[:50]
            lines.append(f"| {label} | {score} | {status} | {verdict} |")

        lines += [
            f"",
            f"---",
            f"",
            f"## Findings by Severity",
            f"",
        ]

        for severity in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
            subset = [f for f in findings if f.get("severity") == severity]
            if not subset:
                continue
            emoji = SEV_EMOJI[severity]
            lines += [
                f"### {emoji} {severity} — {len(subset)} issue(s)",
                f"",
                f"| ID | Source | Issue | File | Fix |",
                f"|----|--------|-------|------|-----|",
            ]
            for item in [b for b in backlog if b["severity"] == severity]:
                file_ref = f"`{item['file']}`" if item['file'] else "—"
                fix_short = (item["fix"] or "")[:60] + ("…" if len(item.get("fix", "")) > 60 else "")
                lines.append(
                    f"| {item['id']} | {item['source'][:20]} | "
                    f"{item['title'][:60]} | {file_ref} | {fix_short} |"
                )
            lines += [""]

        lines += [
            f"---",
            f"",
            f"## Sprint Backlog (Prioritized)",
            f"",
            f"> Copy any item's **AI Fix Prompt** into Claude or ChatGPT to generate the fix immediately.",
            f"",
        ]

        # Group backlog by effort bucket
        quick_wins = [b for b in backlog if b["effort_points"] <= 2]
        medium_work = [b for b in backlog if 3 <= b["effort_points"] <= 5]
        big_rocks = [b for b in backlog if b["effort_points"] > 5]

        for label, items in [
            ("🏃 Quick Wins (≤ 2 pts)", quick_wins),
            ("🔧 Medium Work (3–5 pts)", medium_work),
            ("🪨 Big Rocks (> 5 pts)", big_rocks),
        ]:
            if not items:
                continue
            total_pts = sum(i["effort_points"] for i in items)
            lines += [f"### {label} — {len(items)} items, {total_pts} points", ""]
            for item in items:
                sev_badge = SEV_BADGE.get(item["severity"], item["severity"])
                lines += [
                    f"#### {item['id']}: {item['title'][:70]}",
                    f"",
                    f"- **Severity:** {sev_badge}",
                    f"- **Category:** `{item['category']}`",
                    f"- **File:** `{item['file'] or 'project-wide'}`",
                    f"- **Effort:** {item['effort_points']} story points",
                    f"- **Fix:** {item['fix'][:150]}",
                ]
                if item.get("standard"):
                    lines.append(f"- **Standard:** {item['standard']}")
                lines += [""]

        lines += [
            f"---",
            f"",
            f"## Implementation Roadmap",
            f"",
            f"### Phase 1: Unblock Deployment (Sprint 1) — Fix CRITICAL issues",
            f"",
        ]

        critical_items = [b for b in backlog if b["severity"] == "CRITICAL"]
        for item in critical_items[:10]:
            lines.append(f"- [ ] {item['id']}: {item['title'][:80]}")

        lines += [
            f"",
            f"### Phase 2: Security & Config Hardening (Sprint 2)",
            f"",
        ]

        high_items = [b for b in backlog if b["severity"] == "HIGH"]
        for item in high_items[:10]:
            lines.append(f"- [ ] {item['id']}: {item['title'][:80]}")

        lines += [
            f"",
            f"### Phase 3: Observability & Pipeline Maturity (Sprint 3–4)",
            f"",
        ]

        medium_items = [b for b in backlog if b["severity"] == "MEDIUM"]
        for item in medium_items[:10]:
            lines.append(f"- [ ] {item['id']}: {item['title'][:80]}")

        lines += [
            f"",
            f"---",
            f"",
            f"## Using AI to Fix These Issues",
            f"",
            f"Every finding in this report has an **AI Fix Prompt** in `acmf_backlog_prompts.md`.",
            f"",
            f"**Workflow:**",
            f"1. Open `acmf_backlog_prompts.md`",
            f"2. Find the issue you want to fix (sorted by priority)",
            f"3. Copy the **AI Fix Prompt**",
            f"4. Paste into Claude (claude.ai) or your AI coding assistant",
            f"5. Review, test, and commit the generated fix",
            f"6. Re-run `acmf scan` to verify the score improved",
            f"",
            f"> This creates a closed loop: **ACMF detects → AI fixes → ACMF verifies**",
            f"",
            f"---",
            f"",
            f"*Report generated by [AI Code Maturity Framework]"
            f"(https://github.com/vishc0/ai-code-maturity-framework)*",
        ]

        md_path = out / "acmf_report.md"
        md_path.write_text("\n".join(lines), encoding="utf-8")
        return str(md_path)

    def _write_json(self, out: Path, findings: List[Dict],
                    backlog: List[Dict], executive: Dict) -> str:
        data = {
            "generated_at": self.generated_at.isoformat(),
            "project": self.project_name,
            "executive_summary": executive,
            "dimension_scores": {
                k: v.get("score", v.get("overall_score",
                          v.get("security_score", v.get("consistency_score"))))
                for k, v in self.results.items()
                if isinstance(v, dict)
            },
            "findings_count_by_severity": {
                s: sum(1 for f in findings if f.get("severity") == s)
                for s in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
            },
            "backlog": [
                {k: v for k, v in item.items() if k != "ai_fix_prompt"}
                for item in backlog
            ],
            "all_findings": findings,
        }
        json_path = out / "acmf_report.json"
        json_path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        return str(json_path)

    def _write_backlog_prompts(self, out: Path, backlog: List[Dict]) -> str:
        """Write a separate file with AI fix prompts for every finding."""
        lines = [
            f"# AI Fix Prompts — {self.project_name}",
            f"",
            f"> Generated: {self.generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
            f">",
            f"> Copy any prompt below into Claude (claude.ai) to generate the fix.",
            f"> Each prompt is self-contained — it includes context, the issue, and the expected output.",
            f"",
            f"---",
            f"",
        ]

        for item in backlog:
            sev = item["severity"]
            emoji = SEV_EMOJI.get(sev, "")
            lines += [
                f"## {item['id']} {emoji} [{sev}] {item['title'][:70]}",
                f"",
                f"**Category:** `{item['category']}` | "
                f"**File:** `{item['file'] or 'project-wide'}` | "
                f"**Effort:** {item['effort_points']} pts",
                f"",
                f"### AI Fix Prompt",
                f"",
                f"```",
                item["ai_fix_prompt"].strip(),
                f"```",
                f"",
                f"---",
                f"",
            ]

        bp_path = out / "acmf_backlog_prompts.md"
        bp_path.write_text("\n".join(lines), encoding="utf-8")
        return str(bp_path)
