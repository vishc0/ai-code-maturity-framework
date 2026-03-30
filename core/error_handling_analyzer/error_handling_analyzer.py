"""
error_handling_analyzer.py — Deep analysis of error handling quality.

AI generates shallow error handling that looks correct but fails in production:
  - Catches Exception broadly without understanding what can actually be raised
  - Swallows errors silently (bare except: pass)
  - No error context (no logging, no caller info, no correlation)
  - No retry logic for transient failures
  - No circuit breaker patterns for downstream dependencies
  - No custom exception hierarchy (all errors look the same to callers)
  - Returns None or {} on failure instead of raising (callers can't distinguish)
  - No dead letter / error queue for async failures
  - No idempotency for retried operations

Industry Standard Error Handling:
  - Specific exception types (catch what you expect)
  - Error context: always log with exc_info=True + contextual data
  - Custom exception hierarchy aligned to domain
  - Retry with exponential backoff for transient failures (tenacity, backoff)
  - Circuit breaker for external dependencies (pybreaker, resilience4py)
  - Error propagation: wrap low-level exceptions in domain exceptions
  - Return types: use Result types or raise, never return None silently
  - Async: handle unhandled promise rejections / task exceptions
"""

import ast
import re
from typing import Dict, List, Tuple


RETRY_PATTERNS = [
    r'tenacity', r'backoff', r'retry\s*\(', r'@retry',
    r'Retrying', r'retry_with_backoff', r'exponential_backoff',
    r'max_retries', r'retry_count',
]

CIRCUIT_BREAKER_PATTERNS = [
    r'pybreaker', r'circuitbreaker', r'circuit_breaker',
    r'CircuitBreaker', r'@circuit', r'resilience4py',
]

CUSTOM_EXCEPTION_PATTERNS = [
    r'class\s+\w+Exception\s*\(', r'class\s+\w+Error\s*\(',
    r'class\s+\w+Fault\s*\(', r'class\s+\w+Failure\s*\(',
]

DEAD_LETTER_PATTERNS = [
    r'dead_letter', r'dlq', r'dead.letter.queue',
    r'error_queue', r'failed_events',
]

IDEMPOTENCY_PATTERNS = [
    r'idempotency_key', r'idempotent', r'is_duplicate',
    r'already_processed', r'dedup',
]


class ErrorHandlingAnalyzer:
    """
    Performs deep analysis of error handling patterns across a codebase.
    Goes beyond "does try/except exist" to "is the error handling actually robust."
    """

    def __init__(self, scan_result: Dict):
        self.scan_result = scan_result
        self.all_content = "\n".join(f.get("content", "") for f in scan_result.get("files", []))
        self.findings: List[Dict] = []

    def analyze(self) -> Dict:
        pattern_results = {
            "retry_logic": self._any_match(RETRY_PATTERNS),
            "circuit_breaker": self._any_match(CIRCUIT_BREAKER_PATTERNS),
            "custom_exceptions": self._check_custom_exceptions(),
            "dead_letter": self._any_match(DEAD_LETTER_PATTERNS),
            "idempotency": self._any_match(IDEMPOTENCY_PATTERNS),
        }

        per_file = [self._analyze_file(f) for f in self.scan_result.get("files", [])
                    if f.get("language") == "python"]

        aggregate = self._aggregate(per_file)
        score = self._compute_score(pattern_results, aggregate)
        self._generate_findings(pattern_results, aggregate)

        return {
            "score": score,
            "patterns": pattern_results,
            "aggregate": aggregate,
            "per_file": per_file,
            "findings": self.findings,
            "verdict": self._verdict(score),
        }

    def _analyze_file(self, file_meta: Dict) -> Dict:
        content = file_meta.get("content", "")
        path = file_meta["path"]
        result = {
            "path": path,
            "bare_excepts": 0,
            "broad_excepts": 0,
            "silent_excepts": 0,
            "exc_info_missing": 0,
            "none_return_on_error": 0,
            "functions_without_handling": 0,
            "functions_total": 0,
        }

        try:
            tree = ast.parse(content)
        except SyntaxError:
            return result

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                result["functions_total"] += 1
                has_try = any(isinstance(n, ast.Try) for n in ast.walk(node))
                if not has_try:
                    result["functions_without_handling"] += 1

            if isinstance(node, ast.ExceptHandler):
                # Bare except:
                if node.type is None:
                    result["bare_excepts"] += 1

                # except Exception: (too broad)
                elif isinstance(node.type, ast.Name) and node.type.id == "Exception":
                    result["broad_excepts"] += 1

                # Silent: body is only pass or ...
                body = node.body
                if all(isinstance(s, (ast.Pass, ast.Expr)) and
                       (isinstance(s, ast.Pass) or
                        (isinstance(s.value, ast.Constant) and s.value.value is ...))
                       for s in body):
                    result["silent_excepts"] += 1

                # exc_info missing in logging calls
                has_log = any(
                    isinstance(n, ast.Call) and
                    isinstance(getattr(n.func, "attr", None), str) and
                    n.func.attr in ("error", "exception", "critical")
                    for n in ast.walk(ast.Module(body=body, type_ignores=[]))
                )
                has_exc_info = "exc_info" in ast.dump(ast.Module(body=body, type_ignores=[]))
                if has_log and not has_exc_info:
                    result["exc_info_missing"] += 1

                # Returns None implicitly or explicitly on error
                for stmt in body:
                    if isinstance(stmt, ast.Return) and (
                        stmt.value is None or
                        (isinstance(stmt.value, ast.Constant) and stmt.value.value is None)
                    ):
                        result["none_return_on_error"] += 1

        return result

    def _check_custom_exceptions(self) -> Dict:
        custom = re.findall(
            r'class\s+(\w+(?:Exception|Error|Fault|Failure))\s*\((\w+)\)',
            self.all_content
        )
        has_hierarchy = len(custom) > 1
        return {"count": len(custom), "names": [c[0] for c in custom[:5]], "hierarchy": has_hierarchy}

    def _aggregate(self, per_file: List[Dict]) -> Dict:
        return {
            "bare_excepts_total": sum(f["bare_excepts"] for f in per_file),
            "broad_excepts_total": sum(f["broad_excepts"] for f in per_file),
            "silent_excepts_total": sum(f["silent_excepts"] for f in per_file),
            "exc_info_missing_total": sum(f["exc_info_missing"] for f in per_file),
            "none_return_total": sum(f["none_return_on_error"] for f in per_file),
            "functions_without_handling": sum(f["functions_without_handling"] for f in per_file),
            "functions_total": sum(f["functions_total"] for f in per_file),
        }

    def _compute_score(self, patterns: Dict, aggregate: Dict) -> float:
        score = 40.0  # base

        # Positive signals
        if patterns["retry_logic"]: score += 15
        if patterns["circuit_breaker"]: score += 15
        if patterns["custom_exceptions"]["count"] > 0: score += 10
        if patterns["custom_exceptions"]["hierarchy"]: score += 5
        if patterns["idempotency"]: score += 10
        if patterns["dead_letter"]: score += 5

        # Deductions
        score -= min(20, aggregate["bare_excepts_total"] * 5)
        score -= min(15, aggregate["silent_excepts_total"] * 8)
        score -= min(10, aggregate["broad_excepts_total"] * 2)
        score -= min(10, aggregate["exc_info_missing_total"] * 3)
        score -= min(10, aggregate["none_return_total"] * 3)

        total = aggregate["functions_total"]
        if total > 0:
            unhandled_ratio = aggregate["functions_without_handling"] / total
            score -= unhandled_ratio * 20

        return max(0, min(100, round(score, 1)))

    def _generate_findings(self, patterns: Dict, aggregate: Dict):
        if aggregate["bare_excepts_total"] > 0:
            self._add("BARE_EXCEPT_USAGE", "HIGH",
                f"{aggregate['bare_excepts_total']} bare `except:` clauses — catches SystemExit, KeyboardInterrupt",
                "Always name the exception: `except (ValueError, KeyError) as e:`")

        if aggregate["silent_excepts_total"] > 0:
            self._add("SILENT_EXCEPTION_SWALLOWING", "CRITICAL",
                f"{aggregate['silent_excepts_total']} exception handlers with only `pass` — errors disappear silently",
                "At minimum log: `logger.error('Operation failed', exc_info=True)`. "
                "Silent failure is worse than a crash — you have no idea the system is broken.")

        if aggregate["exc_info_missing_total"] > 0:
            self._add("MISSING_EXC_INFO", "MEDIUM",
                f"{aggregate['exc_info_missing_total']} error logs missing exc_info=True — no stack trace in logs",
                "Always use `logger.error('msg', exc_info=True)` in except blocks "
                "to capture the full stack trace.")

        if aggregate["none_return_total"] > 0:
            self._add("NONE_RETURN_ON_ERROR", "MEDIUM",
                f"{aggregate['none_return_total']} functions return None on exception — callers cannot distinguish error from empty",
                "Raise domain exceptions instead of returning None. Callers should use try/except, "
                "not `if result is None` to detect failures.")

        if not patterns["retry_logic"]:
            self._add("NO_RETRY_LOGIC", "HIGH",
                "No retry logic detected for external calls",
                "Add tenacity: `@retry(wait=wait_exponential(multiplier=1, min=1, max=10), "
                "stop=stop_after_attempt(3), retry=retry_if_exception_type(TransientError))`")

        if not patterns["circuit_breaker"]:
            self._add("NO_CIRCUIT_BREAKER", "MEDIUM",
                "No circuit breaker pattern detected for external dependencies",
                "Add pybreaker: `@circuit_breaker` on Stripe, DB, and external API calls. "
                "Prevents cascade failures when a downstream service is degraded.")

        if patterns["custom_exceptions"]["count"] == 0:
            self._add("NO_CUSTOM_EXCEPTIONS", "MEDIUM",
                "No custom exception hierarchy — all errors are bare Exception",
                "Create a domain exception hierarchy: `class PaymentError(Exception): ...`, "
                "`class CardDeclinedError(PaymentError): ...`. Enables precise catching by callers.")

    def _any_match(self, patterns: List[str]) -> bool:
        return any(re.search(p, self.all_content, re.IGNORECASE) for p in patterns)

    def _add(self, category: str, severity: str, message: str, fix: str):
        self.findings.append({
            "category": category, "severity": severity,
            "message": message, "fix": fix,
            "source": "ERROR_HANDLING_ANALYZER"
        })

    def _verdict(self, score: float) -> str:
        if score >= 80: return "✅ ROBUST ERROR HANDLING"
        if score >= 55: return "⚡ ADEQUATE — missing resilience patterns"
        if score >= 30: return "⚠️  FRAGILE — errors will be lost in production"
        return "🚨 BRITTLE — system will fail silently under any stress"
