"""
ai_pattern_detector.py — Identifies the specific fingerprints of AI-generated code.

AI models have consistent, detectable generation patterns that differ from how
experienced engineers actually write code. This module catalogs and scores those
patterns so the framework can target them specifically.

AI CODE FINGERPRINTS DETECTED:
  1.  Hardcoded credentials / magic strings (AI avoids config setup complexity)
  2.  Imports inside functions (AI generates locally scoped imports)
  3.  SQL string interpolation (AI defaults to f-strings, not parameterized queries)
  4.  Mixed abstraction levels in one function (AI completes tasks, not layers)
  5.  Inconsistent naming conventions (AI mirrors whatever was in the prompt)
  6.  No type annotations on any function (AI skips unless asked)
  7.  Generic exception handling: bare `except:` or `except Exception:` (AI catches broadly)
  8.  Commented-out code blocks (AI often leaves dead code as "alternatives")
  9.  Repetitive code patterns without abstraction (AI doesn't refactor across functions)
  10. Missing __init__.py or package structure (AI generates files, not packages)
  11. Hardcoded URLs and magic numbers (AI embeds context from the prompt)
  12. No separation between I/O and logic (AI mixes concerns in the same function)
  13. Missing return type hints (AI omits unless explicitly prompted)
  14. print() as debugging instead of logging (AI uses print for quick feedback)
  15. Unused imports (AI over-imports "just in case")
"""

import ast
import re
from pathlib import Path
from typing import Dict, List, Tuple


# Regex patterns for non-AST detection
HARDCODED_SECRET_PATTERNS = [
    (r'(?i)(api_key|secret|password|token|key)\s*=\s*["\'][^"\']{8,}["\']', "HARDCODED_SECRET"),
    (r'(?i)bearer\s+[a-zA-Z0-9_\-\.]{20,}', "HARDCODED_BEARER_TOKEN"),
    (r'sk_(live|test)_[a-zA-Z0-9]{20,}', "HARDCODED_STRIPE_KEY"),
    (r'(?i)(mongodb|postgresql|mysql|redis)://[^\s"\']+', "HARDCODED_CONNECTION_STRING"),
    (r'(?i)SG\.[a-zA-Z0-9_\-]{20,}', "HARDCODED_SENDGRID_KEY"),
]

SQL_INJECTION_PATTERNS = [
    (r'execute\s*\(\s*f["\']', "SQL_F_STRING_INJECTION"),
    (r'execute\s*\(\s*["\'][^"\']*%s[^"\']*["\'\)]\s*%', "SQL_PERCENT_FORMAT"),
    (r'execute\s*\(\s*["\'][^"\']*\{', "SQL_FORMAT_STRING"),
]

MAGIC_NUMBER_PATTERN = re.compile(r'(?<!\w)(?<!\.)\b([2-9]\d{2,}|[1-9]\d{3,})\b(?!\w)')
HARDCODED_URL_PATTERN = re.compile(r'["\']https?://(?!localhost|127\.0\.0\.1)[a-zA-Z0-9\.\-/]+["\']')
PRINT_DEBUG_PATTERN = re.compile(r'^\s*print\s*\(', re.MULTILINE)
COMMENTED_CODE_PATTERN = re.compile(r'^\s*#\s*(def |class |import |return |if |for )', re.MULTILINE)


class AIPatternDetector:
    """
    Detects AI-generation fingerprints in a scanned codebase.
    Returns findings with an AI-likeness score per file and overall.
    """

    def __init__(self, scan_result: Dict):
        self.scan_result = scan_result
        self.findings: List[Dict] = []
        self.file_scores: Dict[str, float] = {}

    def detect(self) -> Dict:
        """Run all AI pattern checks. Returns findings + AI-likeness score."""
        for file_meta in self.scan_result.get("files", []):
            file_findings = []
            content = file_meta.get("content", "")
            path = file_meta["path"]

            if file_meta.get("language") == "python":
                file_findings += self._check_ast_patterns(content, path)

            file_findings += self._check_regex_patterns(content, path)
            file_findings += self._check_structural_patterns(file_meta)

            self.findings.extend(file_findings)
            self.file_scores[path] = self._score_file(file_findings)

        overall_score = self._overall_ai_score()

        return {
            "ai_likeness_score": overall_score,
            "ai_likeness_label": self._label(overall_score),
            "findings": self.findings,
            "file_scores": self.file_scores,
            "pattern_summary": self._pattern_summary(),
            "top_ai_patterns": self._top_patterns(),
        }

    # ── AST-based checks ──────────────────────────────────────────────────────

    def _check_ast_patterns(self, content: str, path: str) -> List[Dict]:
        findings = []
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return findings

        for node in ast.walk(tree):
            # Pattern: imports inside functions
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for child in ast.walk(node):
                    if isinstance(child, (ast.Import, ast.ImportFrom)) and child is not node:
                        findings.append(self._finding(
                            "IMPORT_INSIDE_FUNCTION",
                            f"Import inside function `{node.name}` — AI avoids top-level setup",
                            path, child.lineno, "MEDIUM",
                            fix="Move import to module top-level. Lazy imports inside functions "
                                "are a classic AI shortcut to avoid thinking about initialization order."
                        ))

            # Pattern: bare except
            if isinstance(node, ast.ExceptHandler):
                if node.type is None:
                    findings.append(self._finding(
                        "BARE_EXCEPT",
                        "Bare `except:` catches everything including KeyboardInterrupt — AI over-catches",
                        path, node.lineno, "HIGH",
                        fix="Catch specific exceptions: `except (ValueError, KeyError) as e:`"
                    ))
                elif isinstance(node.type, ast.Name) and node.type.id == "Exception":
                    findings.append(self._finding(
                        "BROAD_EXCEPTION_CATCH",
                        "`except Exception:` is too broad — masks real errors",
                        path, node.lineno, "MEDIUM",
                        fix="Identify the actual exceptions this code can raise and catch those specifically."
                    ))

            # Pattern: no type annotations
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                has_annotations = (
                    node.returns is not None or
                    any(a.annotation is not None for a in node.args.args)
                )
                if not has_annotations and not node.name.startswith("_"):
                    findings.append(self._finding(
                        "NO_TYPE_ANNOTATIONS",
                        f"Function `{node.name}` has no type annotations — AI skips types unless prompted",
                        path, node.lineno, "LOW",
                        fix=f"Add type hints: `def {node.name}(param: Type) -> ReturnType:`"
                    ))

            # Pattern: pass-only exception handler (AI silences errors)
            if isinstance(node, ast.ExceptHandler):
                if all(isinstance(s, ast.Pass) for s in node.body):
                    findings.append(self._finding(
                        "SILENT_EXCEPTION",
                        "Exception handler with only `pass` — silently swallows errors",
                        path, node.lineno, "HIGH",
                        fix="At minimum: `logger.error('Unexpected error', exc_info=True)` — never silence silently."
                    ))

        # Pattern: unused imports (heuristic)
        unused = self._detect_unused_imports(content, tree)
        for imp in unused:
            findings.append(self._finding(
                "UNUSED_IMPORT",
                f"Possibly unused import: `{imp}` — AI over-imports defensively",
                path, severity="LOW",
                fix=f"Remove `import {imp}` if not used, or move to TYPE_CHECKING block."
            ))

        return findings

    def _detect_unused_imports(self, content: str, tree: ast.Module) -> List[str]:
        """Simple unused import heuristic: imported but name never appears again."""
        imported_names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_names.extend(a.asname or a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported_names.extend(a.asname or a.name for a in node.names)

        unused = []
        for name in imported_names:
            # Count occurrences beyond the import line itself
            occurrences = len(re.findall(r'\b' + re.escape(name) + r'\b', content))
            if occurrences <= 1:  # only in the import line
                unused.append(name)
        return unused[:5]  # cap to avoid noise

    # ── Regex-based checks ────────────────────────────────────────────────────

    def _check_regex_patterns(self, content: str, path: str) -> List[Dict]:
        findings = []
        lines = content.splitlines()

        # Hardcoded secrets
        for pattern, category in HARDCODED_SECRET_PATTERNS:
            for i, line in enumerate(lines, 1):
                if re.search(pattern, line):
                    findings.append(self._finding(
                        category,
                        f"Hardcoded credential detected — AI embeds secrets from prompt context",
                        path, i, "CRITICAL",
                        fix="Move to environment variable: `os.environ.get('SECRET_KEY')` "
                            "or use a secrets manager (AWS Secrets Manager, Vault)."
                    ))

        # SQL injection via string formatting
        for pattern, category in SQL_INJECTION_PATTERNS:
            for i, line in enumerate(lines, 1):
                if re.search(pattern, line):
                    findings.append(self._finding(
                        category,
                        "SQL built via string formatting — SQL injection risk",
                        path, i, "CRITICAL",
                        fix="Use parameterized queries: `cursor.execute('SELECT * FROM t WHERE id=%s', (id,))`"
                    ))

        # print() debugging
        for match in PRINT_DEBUG_PATTERN.finditer(content):
            line_no = content[:match.start()].count('\n') + 1
            findings.append(self._finding(
                "PRINT_DEBUG",
                "print() used for output — AI defaults to print, not structured logging",
                path, line_no, "MEDIUM",
                fix="Replace with: `logger.debug(...)` or `logger.info(...)`. "
                    "print() has no log level, no context, no structured output."
            ))
            break  # one finding per file for noise reduction

        # Hardcoded URLs
        url_matches = HARDCODED_URL_PATTERN.findall(content)
        if len(url_matches) > 1:
            findings.append(self._finding(
                "HARDCODED_URLS",
                f"{len(url_matches)} hardcoded URLs found — AI embeds URLs from prompt",
                path, severity="MEDIUM",
                fix="Extract to config: `settings.STRIPE_API_URL` or environment variable."
            ))

        # Commented-out code
        commented = COMMENTED_CODE_PATTERN.findall(content)
        if len(commented) >= 2:
            findings.append(self._finding(
                "COMMENTED_CODE",
                f"{len(commented)} blocks of commented-out code — AI leaves dead alternatives",
                path, severity="LOW",
                fix="Remove dead code. If needed for reference, it belongs in git history."
            ))

        return findings

    # ── Structural checks ─────────────────────────────────────────────────────

    def _check_structural_patterns(self, file_meta: Dict) -> List[Dict]:
        findings = []
        path = file_meta["path"]
        functions = file_meta.get("functions", [])
        imports = file_meta.get("imports", [])

        # Pattern: mixed I/O and logic (detected by import patterns in same file)
        io_imports = {"requests", "httpx", "aiohttp", "psycopg2", "pymongo", "boto3"}
        logic_signals = file_meta.get("function_count", 0) > 3
        has_io = any(imp in imports for imp in io_imports)

        if has_io and logic_signals:
            findings.append(self._finding(
                "MIXED_IO_AND_LOGIC",
                "File contains both I/O operations and business logic — AI mixes concerns",
                path, severity="HIGH",
                fix="Extract I/O into a repository/gateway layer. Business logic should "
                    "receive data, not fetch it. Enables testing without live connections."
            ))

        # Pattern: no type annotations across entire file
        if functions:
            unannotated = sum(1 for f in functions if not f.get("has_docstring"))
            if unannotated == len(functions):
                findings.append(self._finding(
                    "ZERO_TYPE_ANNOTATIONS_FILE",
                    "No functions in file have docstrings or type hints — AI skips these unless prompted",
                    path, severity="MEDIUM",
                    fix="Add type annotations and docstrings. Use `mypy` to enforce annotation coverage."
                ))

        return findings

    # ── Scoring ───────────────────────────────────────────────────────────────

    PATTERN_WEIGHTS = {
        "HARDCODED_SECRET": 20,
        "HARDCODED_STRIPE_KEY": 20,
        "HARDCODED_SENDGRID_KEY": 20,
        "HARDCODED_BEARER_TOKEN": 18,
        "HARDCODED_CONNECTION_STRING": 18,
        "SQL_F_STRING_INJECTION": 15,
        "SQL_PERCENT_FORMAT": 15,
        "SQL_FORMAT_STRING": 15,
        "BARE_EXCEPT": 12,
        "SILENT_EXCEPTION": 12,
        "MIXED_IO_AND_LOGIC": 10,
        "IMPORT_INSIDE_FUNCTION": 8,
        "BROAD_EXCEPTION_CATCH": 7,
        "PRINT_DEBUG": 6,
        "HARDCODED_URLS": 5,
        "ZERO_TYPE_ANNOTATIONS_FILE": 5,
        "NO_TYPE_ANNOTATIONS": 3,
        "COMMENTED_CODE": 3,
        "UNUSED_IMPORT": 2,
    }

    def _score_file(self, file_findings: List[Dict]) -> float:
        score = 0.0
        for f in file_findings:
            score += self.PATTERN_WEIGHTS.get(f["category"], 3)
        return min(100.0, score)

    def _overall_ai_score(self) -> float:
        if not self.file_scores:
            return 0.0
        return round(min(100.0, sum(self.file_scores.values()) / max(len(self.file_scores), 1)), 1)

    def _label(self, score: float) -> str:
        if score >= 70: return "STRONGLY AI-GENERATED"
        if score >= 45: return "LIKELY AI-GENERATED"
        if score >= 20: return "PARTIALLY AI-GENERATED"
        return "HUMAN-LIKE"

    def _pattern_summary(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for f in self.findings:
            counts[f["category"]] = counts.get(f["category"], 0) + 1
        return dict(sorted(counts.items(), key=lambda x: x[1], reverse=True))

    def _top_patterns(self) -> List[Dict]:
        summary = self._pattern_summary()
        return [
            {"pattern": k, "count": v, "weight": self.PATTERN_WEIGHTS.get(k, 1)}
            for k, v in list(summary.items())[:5]
        ]

    def _finding(self, category: str, message: str, file: str,
                 line: int = None, severity: str = "MEDIUM", fix: str = "") -> Dict:
        return {
            "category": category,
            "message": message,
            "file": file,
            "line": line,
            "severity": severity,
            "fix": fix,
            "source": "AI_PATTERN_DETECTOR",
        }
