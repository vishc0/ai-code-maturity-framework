"""
code_readability_analyzer.py — Measures code readability against human engineering standards.

AI code is "dense" — it technically works but is cognitively expensive to read:
  - Long functions doing many things (high cognitive complexity)
  - Magic numbers without named constants
  - Nested conditionals 4+ levels deep
  - Boolean parameter flags (function does two things)
  - Inconsistent abstraction levels in same function
  - Comments that describe WHAT (obvious) instead of WHY (valuable)
  - Missing module/class/function docstrings
  - Dead code (unreachable, commented-out)
  - Negative conditionals that are hard to reason about
  - Inconsistent return patterns (sometimes dict, sometimes None, sometimes raise)

Readability = "time for a new engineer to understand what this code does"
Goal: < 30 seconds per function at Level 4+
"""

import ast
import re
from typing import Dict, List, Tuple


MAGIC_NUMBER_EXCEPTIONS = {0, 1, -1, 2, 10, 100, 1000}

BOOLEAN_FLAG_PATTERN = re.compile(
    r'def\s+\w+\s*\([^)]*\b(is_\w+|enable\w*|disable\w*|flag|use_\w+|'
    r'with_\w+|include_\w+|skip_\w+)\s*[:=]?\s*bool', re.IGNORECASE
)

NEGATIVE_CONDITION_PATTERN = re.compile(
    r'\bif\s+not\s+\w+\s+and\s+not\b|\bnot\s+\w+\s+or\s+not\b'
)

WHAT_COMMENT_PATTERNS = [
    r'#\s*(set|get|call|check|loop|iterate|add|remove|return|create)',
    r'#\s*(this is|here we|now we|then we)',
]


class CodeReadabilityAnalyzer:
    """
    Measures code readability using cognitive complexity, documentation
    coverage, and human-centric code quality signals.
    """

    def __init__(self, scan_result: Dict):
        self.scan_result = scan_result
        self.findings: List[Dict] = []

    def analyze(self) -> Dict:
        file_results = []
        for file_meta in self.scan_result.get("files", []):
            if file_meta.get("language") == "python":
                file_results.append(self._analyze_file(file_meta))

        aggregate = self._aggregate(file_results)
        score = self._compute_score(aggregate)
        self._generate_findings(aggregate, file_results)

        return {
            "score": score,
            "aggregate": aggregate,
            "per_file": file_results,
            "findings": self.findings,
            "verdict": self._verdict(score),
        }

    def _analyze_file(self, file_meta: Dict) -> Dict:
        content = file_meta.get("content", "")
        path = file_meta["path"]
        result = {
            "path": path,
            "cognitive_complexity": 0,
            "max_nesting_depth": 0,
            "magic_numbers": 0,
            "boolean_flag_params": 0,
            "undocumented_public_fns": 0,
            "total_public_fns": 0,
            "what_comments": 0,
            "negative_conditions": 0,
            "inconsistent_returns": [],
            "long_param_lists": 0,  # > 5 params
        }

        try:
            tree = ast.parse(content)
        except SyntaxError:
            return result

        result["magic_numbers"] = self._count_magic_numbers(tree)
        result["negative_conditions"] = len(NEGATIVE_CONDITION_PATTERN.findall(content))
        result["what_comments"] = sum(
            1 for p in WHAT_COMMENT_PATTERNS
            if re.search(p, content, re.IGNORECASE)
        )

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # Public function documentation
                is_public = not node.name.startswith("_")
                if is_public:
                    result["total_public_fns"] += 1
                    if not ast.get_docstring(node):
                        result["undocumented_public_fns"] += 1

                # Long parameter lists
                all_args = (node.args.args + node.args.posonlyargs +
                            node.args.kwonlyargs)
                if len(all_args) > 5:
                    result["long_param_lists"] += 1

                # Boolean flag parameters
                for arg in all_args:
                    if arg.annotation and isinstance(arg.annotation, ast.Name):
                        if arg.annotation.id == "bool":
                            result["boolean_flag_params"] += 1

                # Cognitive complexity
                cc = self._cognitive_complexity(node)
                result["cognitive_complexity"] += cc

                # Nesting depth
                depth = self._max_nesting(node)
                result["max_nesting_depth"] = max(result["max_nesting_depth"], depth)

                # Inconsistent return patterns
                returns = self._analyze_return_patterns(node)
                if returns["inconsistent"]:
                    result["inconsistent_returns"].append({
                        "function": node.name, "issue": returns["issue"]
                    })

        return result

    def _cognitive_complexity(self, node: ast.AST) -> int:
        """
        Simplified cognitive complexity (subset of SonarSource's definition).
        Increments for: if/elif/else, for, while, try/except, nested functions, recursion.
        """
        complexity = 0
        nesting = 0

        def visit(n, depth=0):
            nonlocal complexity, nesting
            increment = 0

            if isinstance(n, (ast.If, ast.For, ast.While, ast.ExceptHandler)):
                increment = 1 + depth  # nesting penalty
            elif isinstance(n, ast.BoolOp):
                increment = 1
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n is not node:
                increment = 1  # nested function

            complexity += increment
            for child in ast.iter_child_nodes(n):
                if isinstance(n, (ast.If, ast.For, ast.While, ast.Try)):
                    visit(child, depth + 1)
                else:
                    visit(child, depth)

        visit(node)
        return complexity

    def _max_nesting(self, node: ast.AST) -> int:
        """Find maximum nesting depth of control flow."""
        def depth(n, current=0):
            if isinstance(n, (ast.If, ast.For, ast.While, ast.With, ast.Try)):
                current += 1
            return max([current] + [depth(c, current) for c in ast.iter_child_nodes(n)])
        return depth(node)

    def _count_magic_numbers(self, tree: ast.AST) -> int:
        count = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant):
                if isinstance(node.value, (int, float)):
                    if node.value not in MAGIC_NUMBER_EXCEPTIONS:
                        count += 1
        return count

    def _analyze_return_patterns(self, node: ast.AST) -> Dict:
        returns = []
        for n in ast.walk(node):
            if isinstance(n, ast.Return):
                if n.value is None:
                    returns.append("none")
                elif isinstance(n.value, ast.Dict):
                    returns.append("dict")
                elif isinstance(n.value, ast.Constant):
                    returns.append(f"const:{type(n.value.value).__name__}")
                else:
                    returns.append("expr")

        unique = set(returns)
        if len(unique) > 2:
            return {"inconsistent": True, "issue": f"Returns {unique} — callers can't rely on type"}
        if "none" in unique and len(unique) > 1:
            return {"inconsistent": True, "issue": "Sometimes returns None, sometimes a value"}
        return {"inconsistent": False, "issue": ""}

    def _aggregate(self, results: List[Dict]) -> Dict:
        return {
            "total_cognitive_complexity": sum(r["cognitive_complexity"] for r in results),
            "max_nesting_depth": max((r["max_nesting_depth"] for r in results), default=0),
            "total_magic_numbers": sum(r["magic_numbers"] for r in results),
            "total_boolean_flags": sum(r["boolean_flag_params"] for r in results),
            "undocumented_public_fns": sum(r["undocumented_public_fns"] for r in results),
            "total_public_fns": sum(r["total_public_fns"] for r in results),
            "total_what_comments": sum(r["what_comments"] for r in results),
            "total_negative_conditions": sum(r["negative_conditions"] for r in results),
            "total_inconsistent_returns": sum(len(r["inconsistent_returns"]) for r in results),
            "total_long_param_lists": sum(r["long_param_lists"] for r in results),
        }

    def _compute_score(self, agg: Dict) -> float:
        score = 100.0
        total_fns = max(agg["total_public_fns"], 1)

        # Documentation
        doc_ratio = 1 - (agg["undocumented_public_fns"] / total_fns)
        score -= (1 - doc_ratio) * 20

        # Cognitive complexity
        avg_cc = agg["total_cognitive_complexity"] / max(total_fns, 1)
        if avg_cc > 15: score -= 20
        elif avg_cc > 8: score -= 10

        # Nesting
        if agg["max_nesting_depth"] > 5: score -= 15
        elif agg["max_nesting_depth"] > 3: score -= 7

        # Magic numbers
        if agg["total_magic_numbers"] > 10: score -= 10
        elif agg["total_magic_numbers"] > 3: score -= 5

        # Other signals
        score -= min(10, agg["total_boolean_flags"] * 3)
        score -= min(10, agg["total_inconsistent_returns"] * 4)
        score -= min(5, agg["total_long_param_lists"] * 3)

        return max(0, min(100, round(score, 1)))

    def _generate_findings(self, agg: Dict, per_file: List[Dict]):
        total_fns = max(agg["total_public_fns"], 1)

        if agg["undocumented_public_fns"] > 0:
            pct = int(agg["undocumented_public_fns"] / total_fns * 100)
            self.findings.append({
                "category": "UNDOCUMENTED_PUBLIC_API", "severity": "MEDIUM",
                "message": f"{agg['undocumented_public_fns']}/{total_fns} public functions ({pct}%) have no docstring",
                "fix": "Add Google-style or NumPy-style docstrings. At minimum: what it does, args, returns, raises.",
                "source": "CODE_READABILITY_ANALYZER"
            })

        if agg["max_nesting_depth"] > 4:
            self.findings.append({
                "category": "DEEP_NESTING", "severity": "HIGH",
                "message": f"Maximum nesting depth of {agg['max_nesting_depth']} — unreadable without tracing control flow",
                "fix": "Flatten with early returns (guard clauses). Extract nested blocks into named functions.",
                "source": "CODE_READABILITY_ANALYZER"
            })

        avg_cc = agg["total_cognitive_complexity"] / max(total_fns, 1)
        if avg_cc > 10:
            self.findings.append({
                "category": "HIGH_COGNITIVE_COMPLEXITY", "severity": "HIGH",
                "message": f"Average cognitive complexity {avg_cc:.1f} per function (target < 8)",
                "fix": "Break complex functions into smaller ones. Each function should do one thing.",
                "source": "CODE_READABILITY_ANALYZER"
            })

        if agg["total_boolean_flags"] > 0:
            self.findings.append({
                "category": "BOOLEAN_FLAG_PARAMETERS", "severity": "MEDIUM",
                "message": f"{agg['total_boolean_flags']} boolean flag parameters — function does two things",
                "fix": "Split into two separate functions instead of `def process(data, is_dry_run: bool)`.",
                "source": "CODE_READABILITY_ANALYZER"
            })

        if agg["total_inconsistent_returns"] > 0:
            self.findings.append({
                "category": "INCONSISTENT_RETURN_TYPES", "severity": "MEDIUM",
                "message": f"{agg['total_inconsistent_returns']} functions with inconsistent return types",
                "fix": "Use Optional[T] as return type annotation. Document when None is returned.",
                "source": "CODE_READABILITY_ANALYZER"
            })

    def _verdict(self, score: float) -> str:
        if score >= 80: return "✅ READABLE CODE"
        if score >= 60: return "⚡ MODERATELY READABLE — some complexity issues"
        if score >= 35: return "⚠️  HARD TO READ — new engineers will struggle"
        return "🚨 UNREADABLE — cognitive load too high for safe maintenance"
