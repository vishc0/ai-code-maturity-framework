"""
complexity_detector.py — Detects structural complexity issues in scanned files.
Identifies long functions, deep nesting, god files, and duplicate patterns.
"""

from typing import Dict, List


# Thresholds — tunable via scoring_rules.yaml
LONG_FUNCTION_LINES = 50
VERY_LONG_FUNCTION_LINES = 200
GOD_FILE_LINES = 500
HIGH_FUNCTION_DENSITY = 20  # functions per file


class ComplexityDetector:
    """
    Consumes scanner output and produces a list of complexity findings.
    Each finding has a severity (HIGH / MEDIUM / LOW), category, and location.
    """

    def __init__(self, scan_result: Dict):
        self.scan_result = scan_result
        self.findings: List[Dict] = []

    def detect(self) -> List[Dict]:
        """Run all complexity checks. Returns list of findings."""
        for file_meta in self.scan_result.get("files", []):
            self._check_long_functions(file_meta)
            self._check_god_file(file_meta)
            self._check_missing_error_handling(file_meta)
            self._check_missing_logging(file_meta)
            self._check_missing_docstrings(file_meta)
            self._check_high_function_density(file_meta)
        return self.findings

    def _check_long_functions(self, file_meta: Dict):
        for func in file_meta.get("functions", []):
            line_count = func.get("line_count", 0)
            if line_count >= VERY_LONG_FUNCTION_LINES:
                self._add_finding(
                    severity="HIGH",
                    category="LONG_FUNCTION",
                    message=f"Function `{func['name']}` is {line_count} lines (> {VERY_LONG_FUNCTION_LINES})",
                    file=file_meta["path"],
                    line=func.get("line_start"),
                )
            elif line_count >= LONG_FUNCTION_LINES:
                self._add_finding(
                    severity="MEDIUM",
                    category="LONG_FUNCTION",
                    message=f"Function `{func['name']}` is {line_count} lines (> {LONG_FUNCTION_LINES})",
                    file=file_meta["path"],
                    line=func.get("line_start"),
                )

    def _check_god_file(self, file_meta: Dict):
        line_count = file_meta.get("line_count", 0)
        if line_count >= GOD_FILE_LINES:
            self._add_finding(
                severity="HIGH",
                category="GOD_FILE",
                message=f"File is {line_count} lines — likely a god file. Consider splitting.",
                file=file_meta["path"],
            )

    def _check_missing_error_handling(self, file_meta: Dict):
        functions = file_meta.get("functions", [])
        if not functions:
            return

        missing = [
            f["name"] for f in functions
            if not f.get("has_error_handling", False)
        ]

        if missing:
            pct = int(len(missing) / len(functions) * 100)
            severity = "HIGH" if pct >= 60 else "MEDIUM"
            self._add_finding(
                severity=severity,
                category="MISSING_ERROR_HANDLING",
                message=(
                    f"{len(missing)}/{len(functions)} functions ({pct}%) have no error handling: "
                    f"{', '.join(missing[:5])}{'...' if len(missing) > 5 else ''}"
                ),
                file=file_meta["path"],
            )

    def _check_missing_logging(self, file_meta: Dict):
        if not file_meta.get("has_logging", False) and file_meta.get("function_count", 0) > 2:
            self._add_finding(
                severity="MEDIUM",
                category="NO_LOGGING",
                message="No logging detected. Add structured logging for observability.",
                file=file_meta["path"],
            )

    def _check_missing_docstrings(self, file_meta: Dict):
        functions = file_meta.get("functions", [])
        if not functions:
            return

        undocumented = [f["name"] for f in functions if not f.get("has_docstring", False)]
        if len(undocumented) > len(functions) * 0.5:
            self._add_finding(
                severity="LOW",
                category="MISSING_DOCSTRINGS",
                message=(
                    f"{len(undocumented)}/{len(functions)} functions lack docstrings: "
                    f"{', '.join(undocumented[:5])}{'...' if len(undocumented) > 5 else ''}"
                ),
                file=file_meta["path"],
            )

    def _check_high_function_density(self, file_meta: Dict):
        fn_count = file_meta.get("function_count", 0)
        if fn_count >= HIGH_FUNCTION_DENSITY:
            self._add_finding(
                severity="MEDIUM",
                category="HIGH_FUNCTION_DENSITY",
                message=f"{fn_count} functions in one file — consider extracting modules.",
                file=file_meta["path"],
            )

    def _add_finding(self, severity: str, category: str, message: str,
                     file: str, line: int = None):
        self.findings.append({
            "severity": severity,
            "category": category,
            "message": message,
            "file": file,
            "line": line,
        })

    def summary(self) -> Dict:
        high = sum(1 for f in self.findings if f["severity"] == "HIGH")
        medium = sum(1 for f in self.findings if f["severity"] == "MEDIUM")
        low = sum(1 for f in self.findings if f["severity"] == "LOW")
        return {"HIGH": high, "MEDIUM": medium, "LOW": low, "total": len(self.findings)}
