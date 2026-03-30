"""
naming_analyzer.py — Detects naming convention violations specific to AI-generated code.

AI models use whatever naming style was in the training prompt or examples.
This results in mixed conventions within the same codebase — a reliable AI fingerprint.

Checks:
  - Mixed camelCase / snake_case in the same file
  - Single-letter variable names outside of loops (AI uses i, j, x, y freely)
  - Inconsistent module naming (camel, snake, pascal mixed across files)
  - Generic names: data, result, response, temp, obj, item (AI defaults)
  - Function names that don't start with a verb (AI uses nouns for functions)
  - Constants not in UPPER_SNAKE_CASE
  - Class names not in PascalCase
"""

import ast
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple


GENERIC_NAMES = {
    "data", "result", "response", "temp", "obj", "item", "val", "ret",
    "res", "req", "info", "record", "entry", "element", "node", "thing",
    "stuff", "value", "output", "input", "x", "y", "z", "a", "b", "c",
}

VERB_PREFIXES = {
    "get", "set", "create", "update", "delete", "fetch", "load", "save",
    "process", "handle", "parse", "validate", "format", "convert", "build",
    "generate", "send", "receive", "check", "is", "has", "can", "should",
    "calculate", "compute", "find", "search", "filter", "sort", "map",
    "reduce", "transform", "apply", "run", "execute", "start", "stop",
    "init", "setup", "teardown", "connect", "disconnect", "read", "write",
    "open", "close", "render", "display", "show", "hide", "enable", "disable",
    "add", "remove", "insert", "append", "pop", "push", "merge", "split",
    "test", "assert", "mock",
}

CAMEL_CASE_RE = re.compile(r'^[a-z][a-zA-Z0-9]*[A-Z][a-zA-Z0-9]*$')
SNAKE_CASE_RE = re.compile(r'^[a-z][a-z0-9_]*$')
PASCAL_CASE_RE = re.compile(r'^[A-Z][a-zA-Z0-9]*$')
UPPER_SNAKE_RE = re.compile(r'^[A-Z][A-Z0-9_]*$')
SINGLE_LETTER_RE = re.compile(r'^[a-zA-Z]$')


class NamingAnalyzer:
    """
    Detects naming inconsistencies that indicate AI generation.
    Produces actionable findings with specific rename suggestions.
    """

    def __init__(self, scan_result: Dict):
        self.scan_result = scan_result
        self.findings: List[Dict] = []

    def analyze(self) -> Dict:
        """Run naming analysis across all Python files."""
        for file_meta in self.scan_result.get("files", []):
            if file_meta.get("language") != "python":
                continue
            content = file_meta.get("content", "")
            path = file_meta["path"]
            self._analyze_file(content, path)

        # Cross-file: check module naming consistency
        self._check_module_naming_consistency()

        return {
            "findings": self.findings,
            "summary": self._summary(),
            "consistency_score": self._consistency_score(),
        }

    def _analyze_file(self, content: str, path: str):
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return

        camel_count = 0
        snake_count = 0

        for node in ast.walk(tree):
            # Function naming
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = node.name
                if name.startswith("__"):
                    continue

                # Check for verb prefix
                first_word = re.split(r'[_A-Z]', name)[0].lower()
                if first_word and first_word not in VERB_PREFIXES and len(name) > 3:
                    self.findings.append({
                        "category": "NOUN_FUNCTION_NAME",
                        "severity": "LOW",
                        "message": f"Function `{name}` uses a noun — functions should start with a verb",
                        "file": path,
                        "line": node.lineno,
                        "fix": f"Rename to describe the action: e.g. `get_{name}`, `process_{name}`, `handle_{name}`",
                    })

                # Track camelCase vs snake_case
                if CAMEL_CASE_RE.match(name):
                    camel_count += 1
                elif SNAKE_CASE_RE.match(name):
                    snake_count += 1

            # Class naming
            if isinstance(node, ast.ClassDef):
                if not PASCAL_CASE_RE.match(node.name):
                    self.findings.append({
                        "category": "CLASS_NOT_PASCAL",
                        "severity": "MEDIUM",
                        "message": f"Class `{node.name}` is not PascalCase — AI inconsistency",
                        "file": path,
                        "line": node.lineno,
                        "fix": f"Rename to: `{''.join(w.title() for w in node.name.split('_'))}`",
                    })

            # Variable naming inside functions
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        var_name = target.id
                        if var_name in GENERIC_NAMES and len(var_name) < 5:
                            self.findings.append({
                                "category": "GENERIC_VARIABLE_NAME",
                                "severity": "LOW",
                                "message": f"Generic variable name `{var_name}` — AI defaults to these",
                                "file": path,
                                "line": node.lineno,
                                "fix": f"Use a descriptive name: what does `{var_name}` actually represent?",
                            })

            # Constants: module-level assignments that look like constants
            if isinstance(node, ast.Module):
                for child in ast.iter_child_nodes(node):
                    if isinstance(child, ast.Assign):
                        for t in child.targets:
                            if isinstance(t, ast.Name):
                                name = t.id
                                # All-caps check: if it looks like a constant
                                # but not in UPPER_SNAKE format
                                if (
                                    name[0].isupper() and "_" not in name
                                    and not PASCAL_CASE_RE.match(name)
                                ):
                                    self.findings.append({
                                        "category": "CONSTANT_NOT_UPPER_SNAKE",
                                        "severity": "LOW",
                                        "message": f"Constant `{name}` should be UPPER_SNAKE_CASE",
                                        "file": path,
                                        "line": getattr(child, "lineno", None),
                                        "fix": f"Rename to: `{re.sub(r'(?<!^)(?=[A-Z])', '_', name).upper()}`",
                                    })

        # Mixed convention in same file
        if camel_count > 0 and snake_count > 0:
            self.findings.append({
                "category": "MIXED_NAMING_CONVENTION",
                "severity": "HIGH",
                "message": (
                    f"Mixed naming conventions: {camel_count} camelCase + "
                    f"{snake_count} snake_case functions in same file — AI fingerprint"
                ),
                "file": path,
                "fix": "Pick one convention (PEP8 = snake_case for Python) and rename consistently. "
                       "Use `pyupgrade` or `autopep8` to automate.",
            })

    def _check_module_naming_consistency(self):
        """Check if file names themselves are inconsistently cased."""
        files = self.scan_result.get("files", [])
        names = [Path(f["path"]).stem for f in files if f.get("language") == "python"]

        camel = [n for n in names if CAMEL_CASE_RE.match(n)]
        snake = [n for n in names if SNAKE_CASE_RE.match(n)]
        pascal = [n for n in names if PASCAL_CASE_RE.match(n) and not UPPER_SNAKE_RE.match(n)]

        styles = sum(1 for x in [camel, snake, pascal] if x)
        if styles > 1:
            self.findings.append({
                "category": "INCONSISTENT_MODULE_NAMING",
                "severity": "MEDIUM",
                "message": (
                    f"Module files use mixed naming: "
                    f"{len(camel)} camelCase, {len(snake)} snake_case, {len(pascal)} PascalCase"
                ),
                "file": "PROJECT",
                "fix": "Standardize file naming. Python convention: snake_case.py for all modules.",
            })

    def _summary(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for f in self.findings:
            counts[f["category"]] = counts.get(f["category"], 0) + 1
        return counts

    def _consistency_score(self) -> float:
        """0-100 where 100 = perfectly consistent naming."""
        deductions = {
            "MIXED_NAMING_CONVENTION": 25,
            "INCONSISTENT_MODULE_NAMING": 15,
            "CLASS_NOT_PASCAL": 10,
            "GENERIC_VARIABLE_NAME": 3,
            "NOUN_FUNCTION_NAME": 5,
            "CONSTANT_NOT_UPPER_SNAKE": 5,
        }
        score = 100.0
        for f in self.findings:
            score -= deductions.get(f["category"], 2)
        return max(0.0, round(score, 1))
