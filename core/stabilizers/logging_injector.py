"""
logging_injector.py — Non-destructively injects structured logging
into Python files that lack it. Generates a patched copy; never overwrites originals.
"""

import ast
import textwrap
from pathlib import Path
from typing import List, Optional


LOGGING_SETUP = """
import logging

logger = logging.getLogger(__name__)
"""

LOG_ENTRY_TEMPLATE = '    logger.debug("Entering {func_name}", extra={{"args": str(locals())}})'
LOG_ERROR_TEMPLATE = '        logger.error("Error in {func_name}: %s", e, exc_info=True)'


class LoggingInjector:
    """
    Reads a Python source file, identifies functions without logging,
    and produces a patched version with entry-point log statements.
    Output is written to a staging directory — never in-place.
    """

    def __init__(self, output_dir: str = ".acmf_staging"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def inject(self, file_path: str) -> Optional[str]:
        """
        Inject logging into a single Python file.
        Returns path to the patched file, or None if injection was skipped.
        """
        source_path = Path(file_path)
        if not source_path.exists() or source_path.suffix != ".py":
            return None

        content = source_path.read_text(encoding="utf-8", errors="ignore")

        # Skip if logging already present
        if "import logging" in content or "from logging" in content:
            print(f"[LOGGING_INJECTOR] Skipping {source_path.name} — logging already present.")
            return None

        patched = self._inject_into_source(content, source_path.name)
        if patched is None:
            return None

        # Write to staging, preserving relative path
        out_path = self.output_dir / source_path.name
        out_path.write_text(patched, encoding="utf-8")
        print(f"[LOGGING_INJECTOR] Patched file written to: {out_path}")
        return str(out_path)

    def _inject_into_source(self, content: str, filename: str) -> Optional[str]:
        try:
            tree = ast.parse(content)
        except SyntaxError as e:
            print(f"[LOGGING_INJECTOR] Cannot parse {filename}: {e}")
            return None

        lines = content.splitlines(keepends=True)

        # Find insertion point (after module docstring / existing imports)
        insert_at_line = self._find_import_block_end(tree) + 1

        # Inject logging import block
        logging_block = LOGGING_SETUP.splitlines(keepends=True)
        lines = lines[:insert_at_line] + logging_block + lines[insert_at_line:]

        # Inject logger.debug at the start of each function
        # Work backwards so line offsets stay valid
        offset = len(logging_block)
        functions = sorted(
            [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))],
            key=lambda n: n.lineno,
            reverse=True,
        )

        for func in functions:
            # Adjusted line number after our insertion above
            adjusted_line = func.lineno + offset  # 1-indexed -> 0-indexed below
            body_start_line = adjusted_line  # line of "def ..."

            # Find first non-docstring line in body
            first_body_line = body_start_line  # will be refined
            for child in func.body:
                if isinstance(child, ast.Expr) and isinstance(child.value, ast.Constant):
                    first_body_line = child.end_lineno + offset
                else:
                    first_body_line = child.lineno + offset - 1
                    break

            indent = self._detect_indent(lines, body_start_line)
            log_line = f"{indent}    logger.debug('Entering {func.name}')\n"

            insert_idx = first_body_line  # 0-indexed
            lines.insert(insert_idx, log_line)
            offset += 1  # each insertion shifts subsequent lines

        return "".join(lines)

    def _find_import_block_end(self, tree: ast.Module) -> int:
        """Return the last line of the import block (0-indexed)."""
        last_import_line = 0
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                last_import_line = max(last_import_line, node.lineno)
        return last_import_line

    def _detect_indent(self, lines: List[str], def_line_1indexed: int) -> str:
        """Detect indentation used at a given line number (1-indexed)."""
        idx = def_line_1indexed - 1
        if 0 <= idx < len(lines):
            line = lines[idx]
            return " " * (len(line) - len(line.lstrip()))
        return ""
