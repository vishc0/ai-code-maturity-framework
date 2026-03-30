"""
dependency_mapper.py — Maps inter-module dependencies and detects
tight coupling, circular imports, and missing abstraction layers.
"""

from collections import defaultdict
from typing import Dict, List, Set, Tuple


class DependencyMapper:
    """
    Builds a dependency graph from scanner output.
    Identifies coupling problems and architectural anti-patterns.
    """

    def __init__(self, scan_result: Dict):
        self.scan_result = scan_result
        self.graph: Dict[str, Set[str]] = defaultdict(set)
        self.findings: List[Dict] = []

    def map(self) -> Dict:
        """Build dependency graph and analyze for issues."""
        files = self.scan_result.get("files", [])

        # Build module name -> file path index
        module_index = {}
        for f in files:
            module_name = f["path"].replace("/", ".").replace("\\", ".").replace(".py", "")
            module_index[module_name] = f["path"]

        # Build edges
        for f in files:
            src = f["path"]
            for imp in f.get("imports", []):
                # Only track internal imports (not stdlib/third-party)
                for mod_name, mod_path in module_index.items():
                    if imp in mod_name or mod_name.endswith(imp.split(".")[-1]):
                        self.graph[src].add(mod_path)

        # Detect issues
        self._detect_high_fan_in()
        self._detect_circular_dependencies()
        self._detect_isolated_modules()

        return {
            "graph": {k: list(v) for k, v in self.graph.items()},
            "findings": self.findings,
            "stats": {
                "total_edges": sum(len(v) for v in self.graph.values()),
                "most_coupled_files": self._top_coupled(3),
            },
        }

    def _detect_high_fan_in(self, threshold: int = 5):
        """Files depended on by many others — fragile hubs."""
        reverse: Dict[str, int] = defaultdict(int)
        for deps in self.graph.values():
            for dep in deps:
                reverse[dep] += 1

        for path, count in reverse.items():
            if count >= threshold:
                self.findings.append({
                    "severity": "HIGH",
                    "category": "HIGH_FAN_IN",
                    "message": f"{count} files depend on `{path}` — high coupling risk.",
                    "file": path,
                })

    def _detect_circular_dependencies(self):
        """DFS-based cycle detection in the dependency graph."""
        visited: Set[str] = set()
        rec_stack: Set[str] = set()

        def dfs(node: str) -> bool:
            visited.add(node)
            rec_stack.add(node)
            for neighbor in self.graph.get(node, []):
                if neighbor not in visited:
                    if dfs(neighbor):
                        return True
                elif neighbor in rec_stack:
                    self.findings.append({
                        "severity": "HIGH",
                        "category": "CIRCULAR_DEPENDENCY",
                        "message": f"Circular dependency detected involving `{node}` → `{neighbor}`",
                        "file": node,
                    })
                    return True
            rec_stack.discard(node)
            return False

        for node in list(self.graph.keys()):
            if node not in visited:
                dfs(node)

    def _detect_isolated_modules(self):
        """Files with no imports and no dependents — dead code candidates."""
        all_files = {f["path"] for f in self.scan_result.get("files", [])}
        all_depended_on = {dep for deps in self.graph.values() for dep in deps}

        for f in all_files:
            if f not in self.graph and f not in all_depended_on:
                if self.scan_result.get("total_files", 0) > 5:  # skip tiny projects
                    self.findings.append({
                        "severity": "LOW",
                        "category": "ISOLATED_MODULE",
                        "message": f"`{f}` has no imports and nothing depends on it — possible dead code.",
                        "file": f,
                    })

    def _top_coupled(self, n: int) -> List[Tuple[str, int]]:
        scores = {k: len(v) for k, v in self.graph.items()}
        return sorted(scores.items(), key=lambda x: x[1], reverse=True)[:n]
