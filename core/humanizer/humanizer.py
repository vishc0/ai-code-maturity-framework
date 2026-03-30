"""
humanizer.py — The core "AI-to-Human" transformation engine.

Takes AI pattern findings and produces a structured humanization plan with:
  - Prioritized refactoring steps
  - Code transformation suggestions (not automatic rewrites)
  - Before/after examples for each pattern
  - Estimated effort per transformation

Philosophy:
  AI code is not "wrong" — it's incomplete. The humanizer bridges the gap between
  "code that works" and "code that a senior engineer would be proud to own."

  We NEVER auto-rewrite logic. We produce staged transformation artifacts:
  1. Annotated source (inline TODO comments at problem locations)
  2. Transformation plan (ordered steps with effort estimates)
  3. Boilerplate generators (config classes, repository stubs, etc.)
"""

from pathlib import Path
from typing import Dict, List, Optional
import ast
import re


# Effort estimates in story points (rough)
EFFORT_MAP = {
    "HARDCODED_SECRET": ("Extract secrets to env/config", 1),
    "HARDCODED_BEARER_TOKEN": ("Extract secrets to env/config", 1),
    "HARDCODED_STRIPE_KEY": ("Extract secrets to env/config", 1),
    "HARDCODED_CONNECTION_STRING": ("Extract connection strings to config", 1),
    "SQL_F_STRING_INJECTION": ("Parameterize SQL queries", 2),
    "SQL_PERCENT_FORMAT": ("Parameterize SQL queries", 2),
    "BARE_EXCEPT": ("Narrow exception handling", 1),
    "SILENT_EXCEPTION": ("Add error logging to exception handlers", 1),
    "BROAD_EXCEPTION_CATCH": ("Narrow exception handling", 1),
    "IMPORT_INSIDE_FUNCTION": ("Move imports to module top-level", 1),
    "MIXED_IO_AND_LOGIC": ("Extract repository/gateway layer", 5),
    "PRINT_DEBUG": ("Replace print with structured logging", 1),
    "NO_TYPE_ANNOTATIONS": ("Add type annotations", 2),
    "HARDCODED_URLS": ("Extract URLs to config/settings", 1),
    "COMMENTED_CODE": ("Remove dead code", 1),
    "UNUSED_IMPORT": ("Remove unused imports", 1),
    "GOD_FILE": ("Split into focused modules", 8),
    "LONG_FUNCTION": ("Extract sub-functions or classes", 3),
    "MISSING_ERROR_HANDLING": ("Add error handling boundaries", 3),
    "NO_LOGGING": ("Add structured logging module", 2),
    "HIGH_FAN_IN": ("Introduce abstraction / interface layer", 5),
    "CIRCULAR_DEPENDENCY": ("Restructure dependency graph", 8),
}

# Groups for the transformation plan phases
PHASE_MAP = {
    "PHASE_1_SECURITY": [
        "HARDCODED_SECRET", "HARDCODED_BEARER_TOKEN", "HARDCODED_STRIPE_KEY",
        "HARDCODED_SENDGRID_KEY", "HARDCODED_CONNECTION_STRING",
        "SQL_F_STRING_INJECTION", "SQL_PERCENT_FORMAT", "SQL_FORMAT_STRING",
    ],
    "PHASE_2_OBSERVABILITY": [
        "NO_LOGGING", "PRINT_DEBUG", "SILENT_EXCEPTION",
    ],
    "PHASE_3_RESILIENCE": [
        "MISSING_ERROR_HANDLING", "BARE_EXCEPT", "BROAD_EXCEPTION_CATCH",
    ],
    "PHASE_4_STRUCTURE": [
        "MIXED_IO_AND_LOGIC", "GOD_FILE", "LONG_FUNCTION",
        "IMPORT_INSIDE_FUNCTION", "HIGH_FAN_IN", "CIRCULAR_DEPENDENCY",
    ],
    "PHASE_5_READABILITY": [
        "NO_TYPE_ANNOTATIONS", "ZERO_TYPE_ANNOTATIONS_FILE", "MISSING_DOCSTRINGS",
        "HARDCODED_URLS", "COMMENTED_CODE", "UNUSED_IMPORT",
    ],
}


class Humanizer:
    """
    Produces a humanization plan from AI pattern findings.
    Generates annotated source files and config boilerplate.
    """

    def __init__(self, scan_result: Dict, ai_findings: List[Dict], output_dir: str = ".acmf_staging/humanizer"):
        self.scan_result = scan_result
        self.ai_findings = ai_findings
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def plan(self) -> Dict:
        """Build the full humanization plan."""
        phases = self._build_phases()
        total_effort = sum(
            EFFORT_MAP.get(f["category"], ("", 2))[1]
            for f in self.ai_findings
        )
        unique_patterns = len({f["category"] for f in self.ai_findings})

        return {
            "transformation_plan": phases,
            "total_estimated_effort_points": total_effort,
            "unique_ai_patterns": unique_patterns,
            "total_findings": len(self.ai_findings),
            "quick_wins": self._quick_wins(),
            "high_impact": self._high_impact(),
        }

    def generate_annotated_source(self, file_path: str) -> Optional[str]:
        """
        Generate a copy of a source file with inline TODO annotations
        at every AI pattern location. Does NOT modify logic.
        """
        source_path = Path(self.scan_result["project_path"]) / file_path
        if not source_path.exists():
            return None

        content = source_path.read_text(encoding="utf-8", errors="ignore")
        lines = content.splitlines()

        # Get findings for this file, sorted by line (reverse for insertion)
        file_findings = [
            f for f in self.ai_findings
            if f.get("file") == file_path and f.get("line")
        ]
        file_findings.sort(key=lambda x: x.get("line", 0), reverse=True)

        for finding in file_findings:
            line_idx = finding["line"] - 1
            if 0 <= line_idx < len(lines):
                indent = " " * (len(lines[line_idx]) - len(lines[line_idx].lstrip()))
                todo = (
                    f"{indent}# TODO [ACMF:{finding['category']}] "
                    f"{finding['message'][:80]}"
                )
                if finding.get("fix"):
                    todo += f"\n{indent}# FIX: {finding['fix'][:100]}"
                lines.insert(line_idx, todo)

        out_name = Path(file_path).stem + "_annotated.py"
        out_path = self.output_dir / out_name
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return str(out_path)

    def generate_config_boilerplate(self) -> str:
        """
        Generate a settings.py boilerplate that replaces hardcoded values
        detected across the project.
        """
        secrets_found = [
            f for f in self.ai_findings
            if f["category"] in PHASE_MAP["PHASE_1_SECURITY"]
        ]
        urls_found = [
            f for f in self.ai_findings
            if f["category"] == "HARDCODED_URLS"
        ]

        if not secrets_found and not urls_found:
            return ""

        config_content = '''"""
settings.py — Generated by AI Code Maturity Framework.

Replace hardcoded values detected in the project with environment-backed config.
This file was auto-generated. Review and extend before use.
"""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """
    Application settings loaded from environment variables.
    Never hardcode secrets. Use a .env file locally (add to .gitignore)
    and secret management (AWS Secrets Manager / Vault) in production.
    """

    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str = os.environ.get("DATABASE_URL", "postgresql://localhost/dev")

    # ── External APIs ─────────────────────────────────────────────────────────
    stripe_secret_key: str = os.environ.get("STRIPE_SECRET_KEY", "")
    stripe_api_url: str = os.environ.get("STRIPE_API_URL", "https://api.stripe.com/v1")

    sendgrid_api_key: str = os.environ.get("SENDGRID_API_KEY", "")
    sendgrid_api_url: str = os.environ.get("SENDGRID_API_URL", "https://api.sendgrid.com/v3")

    # ── App config ────────────────────────────────────────────────────────────
    environment: str = os.environ.get("ENVIRONMENT", "development")
    log_level: str = os.environ.get("LOG_LEVEL", "INFO")
    service_name: str = os.environ.get("SERVICE_NAME", "my-service")

    def is_production(self) -> bool:
        return self.environment == "production"

    def validate(self) -> None:
        """Call at app startup to fail fast on missing required config."""
        required = []
        if self.is_production():
            required = ["stripe_secret_key", "sendgrid_api_key", "database_url"]
        for field in required:
            if not getattr(self, field):
                raise EnvironmentError(
                    f"Required setting '{field}' is not set. "
                    f"Set the {field.upper()} environment variable."
                )


# Singleton — import this everywhere instead of os.environ.get() inline
settings = Settings()
'''
        out_path = self.output_dir / "settings.py"
        out_path.write_text(config_content, encoding="utf-8")
        print(f"[HUMANIZER] Config boilerplate written to: {out_path}")
        return str(out_path)

    def generate_repository_stub(self, file_path: str) -> Optional[str]:
        """
        Generate a repository stub to separate I/O from business logic.
        Triggered when MIXED_IO_AND_LOGIC is detected.
        """
        source_path = Path(self.scan_result["project_path"]) / file_path
        if not source_path.exists():
            return None

        module_name = Path(file_path).stem
        stub = f'''"""
{module_name}_repository.py — Generated by AI Code Maturity Framework.

Separates data access from business logic in {file_path}.
Move all database/HTTP calls into this class. Business logic should
only call methods on this repository, never raw DB/HTTP directly.

Pattern: Repository Pattern
See: https://martinfowler.com/eaaCatalog/repository.html
"""
import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class {module_name.title().replace("_", "")}Repository:
    """
    Data access layer for {module_name}.
    Wraps all external I/O (database, HTTP, cache).
    """

    def __init__(self, db_connection, http_client=None):
        """
        Args:
            db_connection: Injected database connection/session.
            http_client: Optional injected HTTP client (requests.Session, httpx.Client).
        """
        self._db = db_connection
        self._http = http_client

    # ── Add your data access methods below ────────────────────────────────────
    # Replace direct DB calls in {file_path} with methods here.
    # Example:

    def find_by_id(self, entity_id: str) -> Optional[Dict]:
        """Fetch a record by ID. Returns None if not found."""
        try:
            cursor = self._db.cursor()
            cursor.execute(
                "SELECT * FROM your_table WHERE id = %s",  # parameterized!
                (entity_id,)
            )
            row = cursor.fetchone()
            return dict(zip([d[0] for d in cursor.description], row)) if row else None
        except Exception as e:
            logger.error("find_by_id failed for %s: %s", entity_id, e, exc_info=True)
            raise

    def save(self, entity: Dict) -> bool:
        """Persist a record. Returns True on success."""
        try:
            # TODO: implement for {module_name}
            raise NotImplementedError
        except Exception as e:
            logger.error("save failed: %s", e, exc_info=True)
            raise
'''
        out_name = f"{module_name}_repository.py"
        out_path = self.output_dir / out_name
        out_path.write_text(stub, encoding="utf-8")
        print(f"[HUMANIZER] Repository stub written to: {out_path}")
        return str(out_path)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _build_phases(self) -> List[Dict]:
        phases = []
        for phase_name, categories in PHASE_MAP.items():
            phase_findings = [f for f in self.ai_findings if f["category"] in categories]
            if not phase_findings:
                continue

            phase_label = phase_name.replace("PHASE_", "Phase ").replace("_", ": ").title()
            items = []
            seen = set()
            for finding in phase_findings:
                cat = finding["category"]
                if cat in seen:
                    continue
                seen.add(cat)
                label, effort = EFFORT_MAP.get(cat, ("Address finding", 2))
                items.append({
                    "category": cat,
                    "action": label,
                    "effort_points": effort,
                    "fix": finding.get("fix", ""),
                    "affected_files": [
                        f["file"] for f in phase_findings if f["category"] == cat
                    ][:5],
                })

            phases.append({
                "phase": phase_name,
                "label": phase_label,
                "total_findings": len(phase_findings),
                "estimated_effort": sum(i["effort_points"] for i in items),
                "items": items,
            })
        return phases

    def _quick_wins(self) -> List[Dict]:
        """Findings that are 1 effort point — do these first."""
        wins = []
        seen = set()
        for f in self.ai_findings:
            cat = f["category"]
            if cat in seen:
                continue
            _, effort = EFFORT_MAP.get(cat, ("", 99))
            if effort == 1:
                seen.add(cat)
                wins.append({
                    "category": cat,
                    "message": f["message"],
                    "fix": f.get("fix", ""),
                    "file": f["file"],
                })
        return wins[:8]

    def _high_impact(self) -> List[Dict]:
        """Findings with high weight in AI pattern score — biggest humanization ROI."""
        from core.ai_pattern_detector.ai_pattern_detector import AIPatternDetector
        scored = sorted(
            self.ai_findings,
            key=lambda f: AIPatternDetector.PATTERN_WEIGHTS.get(f["category"], 1),
            reverse=True,
        )
        return [
            {"category": f["category"], "file": f["file"], "message": f["message"]}
            for f in scored[:5]
        ]
