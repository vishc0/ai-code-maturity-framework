#!/usr/bin/env python3
"""
ai_maturity_cli.py — Command-line interface for the AI Code Maturity Framework.

Usage:
    python ai_maturity_cli.py scan [--path PATH] [--output FORMAT]
    python ai_maturity_cli.py stabilize [--path PATH] [--step STEP]
    python ai_maturity_cli.py docs [--path PATH]
    python ai_maturity_cli.py report [--path PATH]

Examples:
    python ai_maturity_cli.py scan
    python ai_maturity_cli.py scan --path ./my-service
    python ai_maturity_cli.py scan --output json
    python ai_maturity_cli.py stabilize --step logging
    python ai_maturity_cli.py docs
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Allow running from repo root
sys.path.insert(0, str(Path(__file__).parent))

from core.maturity_engine.scanner import ProjectScanner
from core.maturity_engine.complexity_detector import ComplexityDetector
from core.maturity_engine.dependency_mapper import DependencyMapper
from core.maturity_engine.fragility_detector import FragilityDetector
from core.maturity_engine.maturity_scorer import MaturityScorer
from core.stabilizers.logging_injector import LoggingInjector
from core.stabilizers.error_boundary_generator import ErrorBoundaryGenerator
from core.documentation_engine.module_doc_generator import ModuleDocGenerator


# ─── ANSI color helpers ────────────────────────────────────────────────────────
def c(text, code): return f"\033[{code}m{text}\033[0m"
RED    = lambda t: c(t, "31")
YELLOW = lambda t: c(t, "33")
GREEN  = lambda t: c(t, "32")
CYAN   = lambda t: c(t, "36")
BOLD   = lambda t: c(t, "1")
DIM    = lambda t: c(t, "2")


RISK_COLOR = {
    "CRITICAL": RED,
    "HIGH": RED,
    "MEDIUM": YELLOW,
    "LOW": GREEN,
}

SEVERITY_COLOR = {
    "HIGH": RED,
    "MEDIUM": YELLOW,
    "LOW": DIM,
}


# ─── Main commands ─────────────────────────────────────────────────────────────

def cmd_scan(args):
    project_path = args.path or os.getcwd()
    print(BOLD(f"\n{'='*60}"))
    print(BOLD("  AI CODE MATURITY FRAMEWORK — SCAN"))
    print(BOLD(f"{'='*60}\n"))

    # 1. Scan
    scanner = ProjectScanner(project_path)
    scan_result = scanner.scan()

    # 2. Complexity analysis
    complexity = ComplexityDetector(scan_result)
    complexity_findings = complexity.detect()

    # 3. Dependency mapping
    dep_mapper = DependencyMapper(scan_result)
    dep_result = dep_mapper.map()
    dep_findings = dep_result["findings"]

    # 4. Fragility assessment
    fragility = FragilityDetector(complexity_findings, dep_findings)
    fragility_result = fragility.assess()

    # 5. Maturity scoring
    scorer = MaturityScorer(scan_result, complexity_findings, dep_findings)
    score_result = scorer.score()

    if args.output == "json":
        output = {
            "scan": scan_result,
            "findings": complexity_findings + dep_findings,
            "fragility": fragility_result,
            "maturity": score_result,
        }
        # Don't dump full file content in JSON output
        output["scan"]["files"] = [
            {k: v for k, v in f.items() if k != "content"}
            for f in output["scan"]["files"]
        ]
        print(json.dumps(output, indent=2, default=str))
        return

    _print_report(scan_result, complexity_findings, dep_findings, fragility_result, score_result)

    # Save report
    _save_report(project_path, scan_result, complexity_findings + dep_findings, fragility_result, score_result)


def cmd_stabilize(args):
    project_path = args.path or os.getcwd()
    step = args.step or "all"

    print(BOLD(f"\n{'='*60}"))
    print(BOLD(f"  AI CODE MATURITY FRAMEWORK — STABILIZE [{step.upper()}]"))
    print(BOLD(f"{'='*60}\n"))

    scanner = ProjectScanner(project_path)
    scan_result = scanner.scan()

    python_files = [
        os.path.join(project_path, f["path"])
        for f in scan_result["files"]
        if f["language"] == "python"
    ]

    if step in ("logging", "all"):
        print(CYAN("\n[STEP 1] Injecting structured logging..."))
        injector = LoggingInjector(output_dir=".acmf_staging/logging")
        for fp in python_files:
            injector.inject(fp)
        print(GREEN(f"  ✓ Logging patches written to .acmf_staging/logging/"))

    if step in ("errors", "all"):
        print(CYAN("\n[STEP 2] Generating error boundary wrappers..."))
        generator = ErrorBoundaryGenerator(output_dir=".acmf_staging/error_boundaries")
        for fp in python_files:
            generator.generate(fp)
        print(GREEN(f"  ✓ Safe wrappers written to .acmf_staging/error_boundaries/"))

    print(GREEN("\n✅ Stabilization complete. Review .acmf_staging/ before applying changes.\n"))


def cmd_docs(args):
    project_path = args.path or os.getcwd()

    print(BOLD(f"\n{'='*60}"))
    print(BOLD("  AI CODE MATURITY FRAMEWORK — DOCS"))
    print(BOLD(f"{'='*60}\n"))

    scanner = ProjectScanner(project_path)
    scan_result = scanner.scan()

    doc_gen = ModuleDocGenerator(output_dir="docs/modules")
    created = doc_gen.generate_all(scan_result)

    print(GREEN(f"✅ Generated {len(created)} module documentation files in docs/modules/\n"))
    for path in created:
        print(f"  → {path}")


# ─── Report printer ────────────────────────────────────────────────────────────

def _print_report(scan_result, complexity_findings, dep_findings, fragility, score):
    all_findings = complexity_findings + dep_findings

    print(BOLD("AI CODE MATURITY REPORT"))
    print("─" * 60)
    print(f"Project:         {scan_result['project_name']}")
    print(f"Path:            {scan_result['project_path']}")
    print(f"Language:        {scan_result['primary_language'].title()}")
    print(f"Files scanned:   {scan_result['total_files']}")
    print(f"Scan time:       {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    # Maturity score
    level = score["maturity_level"]
    level_name = score["maturity_level_name"]
    raw = score["maturity_score"]
    bar = _progress_bar(level / 5)

    print(BOLD("MATURITY LEVEL"))
    print(f"  {BOLD(str(raw))} / 5.0   Level {level}: {CYAN(level_name)}")
    print(f"  {bar}")
    print()

    # Fragility
    tier = fragility["risk_tier"]
    color_fn = RISK_COLOR.get(tier, YELLOW)
    print(BOLD("FRAGILITY ASSESSMENT"))
    print(f"  Score:  {color_fn(str(fragility['fragility_score']))} / 100")
    print(f"  Risk:   {color_fn(BOLD(tier))}")
    print(f"  {DIM(fragility['risk_narrative'])}")
    print()

    # Findings grouped by severity
    print(BOLD("FINDINGS"))
    for severity in ["HIGH", "MEDIUM", "LOW"]:
        subset = [f for f in all_findings if f["severity"] == severity]
        if not subset:
            continue
        color_fn = SEVERITY_COLOR[severity]
        print(f"\n  {color_fn(BOLD(f'[{severity}]'))} — {len(subset)} issue(s)")
        for finding in subset[:10]:  # cap at 10 per severity in terminal
            loc = f"  {DIM(finding['file'])}"
            if finding.get("line"):
                loc += f":{finding['line']}"
            print(f"    • {finding['message']}")
            print(f"      {loc}")
        if len(subset) > 10:
            print(f"    {DIM(f'... and {len(subset)-10} more. See full report.')}")

    # Score breakdown
    print(f"\n{BOLD('SCORE BREAKDOWN')}")
    bd = score["score_breakdown"]["positives"]
    checks = [
        ("Logging coverage",       f"{int(bd['has_logging_ratio']*100)}%"),
        ("Error handling coverage", f"{int(bd['has_error_handling_ratio']*100)}%"),
        ("Docstring coverage",      f"{int(bd['has_docstring_ratio']*100)}%"),
        ("Test files present",      "✅" if bd['test_files_present'] else "❌"),
        ("CI/CD config present",    "✅" if bd['ci_config_present'] else "❌"),
        ("No circular deps",        "✅" if bd['no_circular_deps'] else "❌"),
    ]
    for label, val in checks:
        print(f"  {label:<30} {val}")

    # Next steps
    print(f"\n{BOLD('NEXT ITERATION PLAN')}")
    for i, action in enumerate(score["next_level_actions"], 1):
        print(f"  Step {i}: {action}")

    print(f"\n{DIM('Full report saved to: acmf_report.md')}")
    print(BOLD(f"\n{'='*60}\n"))


def _progress_bar(ratio: float, width: int = 30) -> str:
    filled = int(ratio * width)
    bar = "█" * filled + "░" * (width - filled)
    return f"[{bar}] {int(ratio*100)}%"


def _save_report(project_path, scan, findings, fragility, score):
    """Write a machine-readable Markdown report."""
    lines = [
        f"# AI Code Maturity Report — {scan['project_name']}",
        f"",
        f"**Generated:** {datetime.now().isoformat()}",
        f"**Language:** {scan['primary_language']}",
        f"**Files:** {scan['total_files']}",
        f"",
        f"## Maturity Score",
        f"",
        f"**{score['maturity_score']} / 5.0** — Level {score['maturity_level']}: {score['maturity_level_name']}",
        f"",
        f"## Fragility",
        f"",
        f"- **Score:** {fragility['fragility_score']} / 100",
        f"- **Risk Tier:** {fragility['risk_tier']}",
        f"- {fragility['risk_narrative']}",
        f"",
        f"## Findings ({len(findings)} total)",
        f"",
    ]
    for f in findings:
        loc = f["file"]
        if f.get("line"):
            loc += f":{f['line']}"
        lines.append(f"- **[{f['severity']}]** `{loc}` — {f['message']}")

    lines += [
        f"",
        f"## Next Steps",
        f"",
    ]
    for i, action in enumerate(score["next_level_actions"], 1):
        lines.append(f"{i}. {action}")

    report_path = Path(project_path) / "acmf_report.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")


# ─── CLI entry ─────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="ai_maturity_cli",
        description="AI Code Maturity Framework — analyze and stabilize AI-generated code",
    )
    sub = parser.add_subparsers(dest="command")

    # scan
    p_scan = sub.add_parser("scan", help="Analyze project and produce maturity report")
    p_scan.add_argument("--path", help="Project root path (default: cwd)")
    p_scan.add_argument("--output", choices=["text", "json"], default="text")

    # stabilize
    p_stab = sub.add_parser("stabilize", help="Apply non-destructive stabilization patches")
    p_stab.add_argument("--path", help="Project root path")
    p_stab.add_argument("--step", choices=["logging", "errors", "all"], default="all")

    # docs
    p_docs = sub.add_parser("docs", help="Generate module documentation")
    p_docs.add_argument("--path", help="Project root path")

    args = parser.parse_args()

    if args.command == "scan":
        cmd_scan(args)
    elif args.command == "stabilize":
        cmd_stabilize(args)
    elif args.command == "docs":
        cmd_docs(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
