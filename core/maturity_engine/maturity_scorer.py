"""
maturity_scorer.py — Computes the overall maturity level (0.0 – 5.0) of the project
based on positive indicators and deductions from findings.
Maps score to the 6-level maturity model defined in maturity_model/levels.md.
"""

from typing import Dict, List


# --- Positive signal weights ---
POSITIVE_SIGNALS = {
    "has_logging_ratio": 20,        # % of files with logging
    "has_error_handling_ratio": 25, # % of functions with try/except
    "has_docstring_ratio": 10,      # % of functions with docstrings
    "test_files_present": 20,       # any test files detected
    "ci_config_present": 10,        # .github/workflows or Jenkinsfile etc.
    "no_circular_deps": 15,         # no circular dependency findings
}

# --- Deduction weights ---
DEDUCTIONS = {
    "CIRCULAR_DEPENDENCY": 15,
    "HIGH_FAN_IN": 10,
    "MISSING_ERROR_HANDLING": 12,
    "GOD_FILE": 8,
    "LONG_FUNCTION": 5,
    "NO_LOGGING": 8,
}

LEVEL_THRESHOLDS = [
    (90, 5, "Production-Grade Architecture"),
    (72, 4, "Maintainable Human Codebase"),
    (52, 3, "Refactor-Safe"),
    (32, 2, "Stabilized System"),
    (15, 1, "Detectable Structure"),
    (0,  0, "Prompt Prototype"),
]


class MaturityScorer:
    """
    Produces a maturity score from 0.0 to 5.0 and maps it to a named level.
    """

    def __init__(
        self,
        scan_result: Dict,
        complexity_findings: List[Dict],
        dependency_findings: List[Dict],
    ):
        self.scan_result = scan_result
        self.all_findings = complexity_findings + dependency_findings

    def score(self) -> Dict:
        raw = self._compute_raw_score()
        clamped = max(0.0, min(100.0, raw))

        level_int, level_name = self._map_level(clamped)
        maturity_score = round(level_int + (clamped - self._level_floor(level_int)) / 20.0, 2)
        maturity_score = round(min(5.0, max(0.0, maturity_score)), 1)

        return {
            "maturity_score": maturity_score,
            "maturity_level": level_int,
            "maturity_level_name": level_name,
            "raw_score": round(clamped, 1),
            "score_breakdown": self._breakdown(),
            "next_level_actions": self._next_level_actions(level_int),
        }

    def _compute_raw_score(self) -> float:
        score = 0.0
        breakdown = self._breakdown()
        for key, value in breakdown["positives"].items():
            weight = POSITIVE_SIGNALS.get(key, 0)
            score += weight * value

        for key, count in breakdown["deductions"].items():
            weight = DEDUCTIONS.get(key, 0)
            score -= weight * min(count, 3)  # cap penalty at 3 occurrences

        return score

    def _breakdown(self) -> Dict:
        files = self.scan_result.get("files", [])
        total_files = max(len(files), 1)
        all_functions = [f for file in files for f in file.get("functions", [])]
        total_functions = max(len(all_functions), 1)

        logging_files = sum(1 for f in files if f.get("has_logging", False))
        error_handling_fns = sum(1 for f in all_functions if f.get("has_error_handling", False))
        docstring_fns = sum(1 for f in all_functions if f.get("has_docstring", False))

        test_files = sum(1 for f in files if "test" in f["path"].lower())
        ci_files = sum(
            1 for f in files
            if ".github" in f["path"] or "jenkinsfile" in f["path"].lower()
        )
        circular_deps = sum(
            1 for f in self.all_findings if f["category"] == "CIRCULAR_DEPENDENCY"
        )

        deduction_counts: Dict[str, int] = {}
        for finding in self.all_findings:
            cat = finding["category"]
            deduction_counts[cat] = deduction_counts.get(cat, 0) + 1

        return {
            "positives": {
                "has_logging_ratio": logging_files / total_files,
                "has_error_handling_ratio": error_handling_fns / total_functions,
                "has_docstring_ratio": docstring_fns / total_functions,
                "test_files_present": 1.0 if test_files > 0 else 0.0,
                "ci_config_present": 1.0 if ci_files > 0 else 0.0,
                "no_circular_deps": 0.0 if circular_deps > 0 else 1.0,
            },
            "deductions": deduction_counts,
        }

    def _map_level(self, raw: float):
        for threshold, level, name in LEVEL_THRESHOLDS:
            if raw >= threshold:
                return level, name
        return 0, "Prompt Prototype"

    def _level_floor(self, level: int) -> float:
        floors = {5: 90, 4: 72, 3: 52, 2: 32, 1: 15, 0: 0}
        return floors.get(level, 0)

    def _next_level_actions(self, current_level: int) -> List[str]:
        actions = {
            0: [
                "Organize code into modules/packages",
                "Establish a consistent naming convention",
                "Add a README describing what the project does",
            ],
            1: [
                "Add structured logging to all modules",
                "Wrap all external calls in try/except blocks",
                "Add input validation to API/entry-point functions",
            ],
            2: [
                "Extract business logic from API/controller layer",
                "Break god files into focused modules",
                "Add unit tests for core business logic",
            ],
            3: [
                "Reach 60%+ test coverage",
                "Add docstrings to all public functions",
                "Generate architecture documentation",
            ],
            4: [
                "Add health checks and readiness probes",
                "Implement distributed tracing",
                "Establish SLO/SLI definitions",
            ],
            5: [],
        }
        return actions.get(current_level, [])
