"""
scanner.py — Entry-point scanner for AI Code Maturity Framework.
Detects language, walks file tree, and collects raw metadata for analysis.
"""

import os
import ast
import json
from pathlib import Path
from typing import Dict, List, Optional


LANGUAGE_EXTENSIONS = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".java": "java",
    ".go": "go",
    ".rb": "ruby",
    ".cs": "csharp",
    ".cpp": "cpp",
    ".rs": "rust",
}

IGNORE_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    "dist", "build", ".idea", ".vscode", "coverage", ".mypy_cache",
}


class ProjectScanner:
    """
    Scans a project directory and produces a raw metadata map
    consumed by downstream maturity engine components.
    """

    def __init__(self, project_path: str):
        self.project_path = Path(project_path).resolve()
        self.files: List[Dict] = []
        self.language_counts: Dict[str, int] = {}
        self.primary_language: Optional[str] = None

    def scan(self) -> Dict:
        """Run full project scan. Returns structured scan result."""
        print(f"[SCANNER] Scanning: {self.project_path}")

        for root, dirs, files in os.walk(self.project_path):
            # Prune ignored directories in-place
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]

            for filename in files:
                filepath = Path(root) / filename
                ext = filepath.suffix.lower()

                if ext not in LANGUAGE_EXTENSIONS:
                    continue

                language = LANGUAGE_EXTENSIONS[ext]
                self.language_counts[language] = self.language_counts.get(language, 0) + 1

                file_meta = self._analyze_file(filepath, language)
                self.files.append(file_meta)

        self.primary_language = self._detect_primary_language()

        result = {
            "project_path": str(self.project_path),
            "project_name": self.project_path.name,
            "primary_language": self.primary_language,
            "language_distribution": self.language_counts,
            "total_files": len(self.files),
            "files": self.files,
        }

        print(f"[SCANNER] Complete. {len(self.files)} files found. Primary language: {self.primary_language}")
        return result

    def _analyze_file(self, filepath: Path, language: str) -> Dict:
        """Extract per-file metadata."""
        try:
            content = filepath.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            content = ""

        lines = content.splitlines()
        meta = {
            "path": str(filepath.relative_to(self.project_path)),
            "language": language,
            "size_bytes": filepath.stat().st_size,
            "line_count": len(lines),
            "content": content,
        }

        if language == "python":
            meta.update(self._analyze_python(content))
        else:
            meta.update(self._analyze_generic(lines))

        return meta

    def _analyze_python(self, content: str) -> Dict:
        """Deep analysis for Python files using AST."""
        functions = []
        classes = []
        imports = []
        has_logging = False
        has_try_except = False

        try:
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    func_lines = (node.end_lineno or 0) - node.lineno
                    has_error_handling = any(
                        isinstance(n, ast.Try) for n in ast.walk(node)
                    )
                    functions.append({
                        "name": node.name,
                        "line_start": node.lineno,
                        "line_count": func_lines,
                        "has_error_handling": has_error_handling,
                        "has_docstring": (
                            isinstance(node.body[0], ast.Expr)
                            and isinstance(node.body[0].value, ast.Constant)
                            if node.body else False
                        ),
                    })
                elif isinstance(node, ast.ClassDef):
                    classes.append(node.name)
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    if isinstance(node, ast.ImportFrom) and node.module:
                        imports.append(node.module)
                        if "logging" in node.module:
                            has_logging = True
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            imports.append(alias.name)
                            if "logging" in alias.name:
                                has_logging = True
                elif isinstance(node, ast.Try):
                    has_try_except = True
        except SyntaxError:
            pass

        return {
            "functions": functions,
            "classes": classes,
            "imports": imports,
            "has_logging": has_logging,
            "has_try_except": has_try_except,
            "function_count": len(functions),
        }

    def _analyze_generic(self, lines: List[str]) -> Dict:
        """Heuristic analysis for non-Python files."""
        function_count = sum(
            1 for line in lines
            if any(kw in line for kw in ["function ", "def ", "func ", "void ", "public ", "private "])
        )
        has_logging = any(
            kw in line.lower()
            for line in lines
            for kw in ["console.log", "logger.", "log.info", "log.error", "winston", "log4j", "slf4j"]
        )
        has_try_except = any(
            kw in line.lower()
            for line in lines
            for kw in ["try {", "catch(", "except ", "rescue "]
        )
        return {
            "functions": [],
            "function_count": function_count,
            "has_logging": has_logging,
            "has_try_except": has_try_except,
            "imports": [],
            "classes": [],
        }

    def _detect_primary_language(self) -> str:
        if not self.language_counts:
            return "unknown"
        return max(self.language_counts, key=self.language_counts.get)
