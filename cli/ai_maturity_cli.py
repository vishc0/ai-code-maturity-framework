#!/usr/bin/env python3
"""
ai_maturity_cli.py — AI Code Maturity Framework CLI (v2.0)

Commands:
    scan       Full analysis: maturity + AI patterns + security + observability + CI/CD + container + readability
    humanize   AI→Human transformation plan with annotated source files
    security   Dedicated security vulnerability scan
    stabilize  Generate non-destructive stabilization patches
    docs       Auto-generate module documentation
"""

import argparse, json, os, sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.maturity_engine.scanner import ProjectScanner
from core.maturity_engine.complexity_detector import ComplexityDetector
from core.maturity_engine.dependency_mapper import DependencyMapper
from core.maturity_engine.fragility_detector import FragilityDetector
from core.maturity_engine.maturity_scorer import MaturityScorer
from core.stabilizers.logging_injector import LoggingInjector
from core.stabilizers.error_boundary_generator import ErrorBoundaryGenerator
from core.documentation_engine.module_doc_generator import ModuleDocGenerator
from core.ai_pattern_detector.ai_pattern_detector import AIPatternDetector
from core.humanizer.humanizer import Humanizer
from core.security_scanner.security_scanner import SecurityScanner
from core.naming_analyzer.naming_analyzer import NamingAnalyzer
from core.observability_checker.observability_checker import ObservabilityChecker
from core.cicd_analyzer.cicd_analyzer import CICDAnalyzer
from core.config_hygiene_checker.config_hygiene_checker import ConfigHygieneChecker
from core.error_handling_analyzer.error_handling_analyzer import ErrorHandlingAnalyzer
from core.container_runtime_checker.container_runtime_checker import ContainerRuntimeChecker
from core.code_readability_analyzer.code_readability_analyzer import CodeReadabilityAnalyzer
from core.functional_metrics_checker.functional_metrics_checker import FunctionalMetricsChecker


# ─── ANSI helpers ──────────────────────────────────────────────────────────────
def c(t, code): return f"\033[{code}m{t}\033[0m"
RED     = lambda t: c(t, "31");  YELLOW  = lambda t: c(t, "33")
GREEN   = lambda t: c(t, "32");  CYAN    = lambda t: c(t, "36")
BOLD    = lambda t: c(t, "1");   DIM     = lambda t: c(t, "2")
MAGENTA = lambda t: c(t, "35");  WHITE   = lambda t: c(t, "37")

SEV_COLOR = {"CRITICAL": RED, "HIGH": RED, "MEDIUM": YELLOW, "LOW": DIM}
SCORE_COLOR = lambda s: GREEN(str(s)) if s >= 70 else (YELLOW(str(s)) if s >= 40 else RED(str(s)))


# ─── cmd_scan ──────────────────────────────────────────────────────────────────

def cmd_scan(args):
    project_path = args.path or os.getcwd()
    print(BOLD(f"\n{'='*65}"))
    print(BOLD("  AI CODE MATURITY FRAMEWORK  v2.0  —  FULL SCAN"))
    print(BOLD(f"{'='*65}\n"))

    # ── Core engine ──
    scanner = ProjectScanner(project_path)
    scan_result = scanner.scan()

    complexity = ComplexityDetector(scan_result)
    complexity_findings = complexity.detect()

    dep_mapper = DependencyMapper(scan_result)
    dep_findings = dep_mapper.map()["findings"]

    fragility = FragilityDetector(complexity_findings, dep_findings)
    fragility_result = fragility.assess()

    scorer = MaturityScorer(scan_result, complexity_findings, dep_findings)
    score_result = scorer.score()

    # ── New domain checkers ──
    ai_result     = AIPatternDetector(scan_result).detect()
    sec_result    = SecurityScanner(scan_result).scan()
    naming_result = NamingAnalyzer(scan_result).analyze()
    obs_result    = ObservabilityChecker(scan_result).check()
    cicd_result   = CICDAnalyzer(project_path, scan_result).analyze()
    cfg_result    = ConfigHygieneChecker(project_path, scan_result).check()
    err_result    = ErrorHandlingAnalyzer(scan_result).analyze()
    ctr_result    = ContainerRuntimeChecker(project_path, scan_result).check()
    read_result   = CodeReadabilityAnalyzer(scan_result).analyze()
    func_result   = FunctionalMetricsChecker(project_path, scan_result).check()
    human_plan    = Humanizer(scan_result, ai_result["findings"]).plan()

    if args.output == "json":
        _output_json(scan_result, complexity_findings, dep_findings, fragility_result,
                     score_result, ai_result, sec_result, naming_result, obs_result,
                     cicd_result, cfg_result, err_result, ctr_result, read_result,
                     func_result, human_plan)
        return

    _print_scan(scan_result, complexity_findings, dep_findings, fragility_result,
                score_result, ai_result, sec_result, naming_result, obs_result,
                cicd_result, cfg_result, err_result, ctr_result, read_result,
                func_result, human_plan)

    _save_report(project_path, scan_result, score_result, ai_result, sec_result,
                 obs_result, cicd_result, cfg_result, err_result, ctr_result,
                 read_result, func_result, complexity_findings + dep_findings, human_plan)


def _print_scan(scan, cf, df, frag, score, ai, sec, naming, obs,
                cicd, cfg, err, ctr, read, func, plan):
    all_findings = cf + df

    # ── Header ──
    print(BOLD("AI CODE MATURITY REPORT"))
    print("─" * 65)
    print(f"  Project   : {BOLD(scan['project_name'])}")
    print(f"  Language  : {scan['primary_language'].title()}")
    print(f"  Files     : {scan['total_files']}")
    print(f"  Scanned   : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    # ── Maturity score ──
    level = score["maturity_level"]
    mat   = score["maturity_score"]
    bar   = _bar(level / 5)
    print(BOLD("MATURITY  ") + f"{BOLD(str(mat))} / 5.0   Level {level}: {CYAN(score['maturity_level_name'])}")
    print(f"  {bar}")
    print()

    # ── Dashboard table ──
    print(BOLD("DIMENSION SCORES"))
    print(f"  {'Dimension':<30} {'Score':>6}  {'Verdict'}")
    print(f"  {'─'*30} {'─'*6}  {'─'*35}")
    rows = [
        ("AI-Likeness (lower=better)", 100 - ai["ai_likeness_score"],  ai["ai_likeness_label"]),
        ("Security",                    sec["security_score"],          sec["verdict"]),
        ("Config Hygiene",              cfg["score"],                   cfg["verdict"]),
        ("Observability",               obs["overall_score"],           obs["verdict"]),
        ("CI/CD Pipeline",              cicd["score"],                  cicd["verdict"]),
        ("Container / Runtime",         ctr["score"],                   ctr["verdict"]),
        ("Error Handling",              err["score"],                   err["verdict"]),
        ("Code Readability",            read["score"],                  read["verdict"]),
        ("Functional & Tests",          func["score"],                  func["verdict"]),
        ("Naming Consistency",          naming["consistency_score"],    ""),
    ]
    for label, s, verdict in rows:
        score_str = SCORE_COLOR(round(s, 0))
        print(f"  {label:<30} {score_str:>6}  {DIM(verdict[:40])}")
    print()

    # ── Security block (always show if critical) ──
    if sec["critical_count"] > 0:
        print(RED(BOLD(f"  🚨 SECURITY: {sec['critical_count']} CRITICAL issue(s) — DO NOT DEPLOY")))
        for f in sec["findings"][:3]:
            if f["severity"] == "CRITICAL":
                print(f"     • {f['id']} {f['message']}")
                print(f"       {DIM(f['file'])}:{f.get('line','?')}")
                print(f"       {CYAN('Fix:')} {f['fix'][:90]}")
        print()

    # ── All findings grouped by source ──
    all_domain_findings = (
        [dict(f, source="STRUCTURAL") for f in all_findings] +
        ai["findings"] + sec["findings"] + obs["findings"] +
        cicd["findings"] + cfg["findings"] + err["findings"] +
        ctr["findings"] + read["findings"] + func["findings"]
    )

    for severity in ["CRITICAL", "HIGH", "MEDIUM"]:
        subset = [f for f in all_domain_findings if f.get("severity") == severity]
        if not subset: continue
        col = SEV_COLOR[severity]
        print(f"  {col(BOLD(f'[{severity}]'))} — {len(subset)} issue(s)")
        for finding in subset[:6]:
            src = finding.get("source", "")
            print(f"    • [{DIM(src[:20])}] {finding['message'][:70]}")
            if finding.get("fix"):
                print(f"      {CYAN('→')} {finding['fix'][:90]}")
        if len(subset) > 6:
            print(f"    {DIM(f'... +{len(subset)-6} more in acmf_report.md')}")
        print()

    # ── Score breakdown ──
    print(BOLD("SCORE BREAKDOWN"))
    bd = score["score_breakdown"]["positives"]
    checks = [
        ("Structured logging",          "✅" if obs["logging"]["detected"].get("structured") else "❌"),
        ("Distributed tracing",         "✅" if obs["otel_compliant"] else "❌"),
        ("Error handling coverage",     f"{int(bd['has_error_handling_ratio']*100)}%"),
        ("Test files present",          "✅" if bd['test_files_present'] else "❌"),
        ("CI/CD pipeline",              "✅" if cicd["ci_files_found"] > 0 else "❌"),
        ("Security gates in CI",        "✅" if cicd["gates"].get("sast") else "❌"),
        ("Container configured",        "✅" if ctr["dockerfile"]["found"] else "❌"),
        ("Config validation",           "✅" if cfg["results"].get("config_validation") else "❌"),
        ("Custom exceptions",           "✅" if err["patterns"]["custom_exceptions"]["count"] > 0 else "❌"),
        ("Business metrics",            "✅" if func["business_metrics"]["has_business_events"] else "❌"),
        ("Dependency lockfile",         "✅" if func["dependencies"]["has_lockfile"] else "❌"),
        ("No circular deps",            "✅" if bd['no_circular_deps'] else "❌"),
    ]
    for label, val in checks:
        icon = val if val in ("✅", "❌") else val
        print(f"  {label:<35} {icon}")
    print()

    # ── Humanization quick wins ──
    if plan["quick_wins"]:
        print(BOLD("HUMANIZATION QUICK WINS  ") + DIM("(each ~1 story point)"))
        for win in plan["quick_wins"][:5]:
            print(f"  ✦ {win['category']}: {win['message'][:65]}")
    print()

    # ── Next steps ──
    print(BOLD("NEXT ITERATION PLAN"))
    for i, action in enumerate(score["next_level_actions"], 1):
        print(f"  Step {i}: {action}")

    print(f"\n  {DIM('Full report → acmf_report.md')}")
    print(BOLD(f"\n{'='*65}\n"))


# ─── cmd_humanize ──────────────────────────────────────────────────────────────

def cmd_humanize(args):
    project_path = args.path or os.getcwd()
    print(BOLD(f"\n{'='*65}"))
    print(BOLD("  AI CODE MATURITY FRAMEWORK — HUMANIZE"))
    print(BOLD(f"{'='*65}\n"))

    scanner    = ProjectScanner(project_path)
    scan_result= scanner.scan()
    ai_result  = AIPatternDetector(scan_result).detect()
    humanizer  = Humanizer(scan_result, ai_result["findings"])
    plan       = humanizer.plan()

    config_path= humanizer.generate_config_boilerplate()
    annotated  = []
    for fm in scan_result["files"]:
        if fm["language"] == "python":
            p = humanizer.generate_annotated_source(fm["path"])
            if p: annotated.append(p)
            if any(f["category"] == "MIXED_IO_AND_LOGIC" and f["file"] == fm["path"]
                   for f in ai_result["findings"]):
                humanizer.generate_repository_stub(fm["path"])

    ai_score = ai_result["ai_likeness_score"]
    ai_label = ai_result["ai_likeness_label"]
    ai_color = RED if ai_score > 60 else (YELLOW if ai_score > 30 else GREEN)
    print(f"  AI-Likeness: {ai_color(BOLD(str(ai_score)))} / 100 — {ai_color(ai_label)}")
    print(f"  Patterns detected: {len(ai_result['findings'])}")
    print(f"  Estimated effort: {plan['total_estimated_effort_points']} story points\n")

    print(BOLD("QUICK WINS:"))
    for w in plan["quick_wins"][:6]:
        print(f"  ✦ [{w['category']}] {w['message'][:65]}")
        print(f"    {DIM(w['fix'][:90])}")

    print(f"\n{BOLD('TRANSFORMATION PHASES:')}")
    for phase in plan["transformation_plan"]:
        print(f"\n  {CYAN(phase['label'])} ({phase['estimated_effort']} pts)")
        for item in phase["items"]:
            print(f"    → {item['action']}  [{', '.join(item['affected_files'][:2])}]")

    print(f"\n{BOLD('GENERATED ARTIFACTS:')}")
    if config_path: print(f"  ✓ Config boilerplate → {config_path}")
    for p in annotated:   print(f"  ✓ Annotated source   → {p}")
    print(GREEN("\n✅ Review .acmf_staging/humanizer/ before applying.\n"))


# ─── cmd_security ─────────────────────────────────────────────────────────────

def cmd_security(args):
    project_path = args.path or os.getcwd()
    print(BOLD(f"\n{'='*65}"))
    print(BOLD("  AI CODE MATURITY FRAMEWORK — SECURITY SCAN"))
    print(BOLD(f"{'='*65}\n"))
    scan_result = ProjectScanner(project_path).scan()
    result = SecurityScanner(scan_result).scan()
    cfg = ConfigHygieneChecker(project_path, scan_result).check()

    v_color = RED if "BLOCKED" in result["verdict"] or "HIGH RISK" in result["verdict"] else (
        YELLOW if "REVIEW" in result["verdict"] else GREEN)
    print(f"  {BOLD('VERDICT:')} {v_color(result['verdict'])}")
    print(f"  Security Score: {BOLD(str(result['security_score']))} / 100  "
          f"Config Score: {BOLD(str(cfg['score']))} / 100\n")

    for sev in ["CRITICAL", "HIGH", "MEDIUM"]:
        findings = [f for f in result["findings"] + cfg["findings"] if f.get("severity") == sev]
        if not findings: continue
        print(f"  {SEV_COLOR[sev](BOLD(f'[{sev}]'))} — {len(findings)}")
        for f in findings[:8]:
            print(f"    • {f.get('id','') or f['category']}: {f['message']}")
            if f.get("fix"): print(f"      {CYAN('Fix:')} {f['fix'][:100]}")
            owasp = f.get("owasp", "")
            if owasp: print(f"      {DIM(owasp)}")
        print()


# ─── cmd_stabilize ────────────────────────────────────────────────────────────

def cmd_stabilize(args):
    project_path = args.path or os.getcwd()
    step = args.step or "all"
    print(BOLD(f"\n  AI CODE MATURITY FRAMEWORK — STABILIZE [{step.upper()}]\n"))
    scanner     = ProjectScanner(project_path)
    scan_result = scanner.scan()
    python_files= [os.path.join(project_path, f["path"])
                   for f in scan_result["files"] if f["language"] == "python"]

    if step in ("logging", "all"):
        print(CYAN("\n[STEP 1] Injecting structured logging..."))
        inj = LoggingInjector(output_dir=".acmf_staging/logging")
        for fp in python_files: inj.inject(fp)
        print(GREEN("  ✓ → .acmf_staging/logging/"))

    if step in ("errors", "all"):
        print(CYAN("\n[STEP 2] Generating error boundaries..."))
        gen = ErrorBoundaryGenerator(output_dir=".acmf_staging/error_boundaries")
        for fp in python_files: gen.generate(fp)
        print(GREEN("  ✓ → .acmf_staging/error_boundaries/"))

    print(GREEN("\n✅ Review .acmf_staging/ before applying.\n"))


# ─── cmd_docs ─────────────────────────────────────────────────────────────────

def cmd_docs(args):
    project_path = args.path or os.getcwd()
    scan_result  = ProjectScanner(project_path).scan()
    created      = ModuleDocGenerator(output_dir="docs/modules").generate_all(scan_result)
    print(GREEN(f"\n✅ Generated {len(created)} module docs in docs/modules/\n"))


# ─── helpers ──────────────────────────────────────────────────────────────────

def _bar(ratio: float, w: int = 28) -> str:
    f = int(ratio * w)
    return f"[{'█'*f}{'░'*(w-f)}] {int(ratio*100)}%"


def _output_json(scan, cf, df, frag, score, ai, sec, naming, obs,
                 cicd, cfg, err, ctr, read, func, plan):
    out = {
        "scan": {k: v for k, v in scan.items() if k != "files"},
        "maturity": score,
        "fragility": frag,
        "ai_patterns": {k: v for k, v in ai.items() if k != "findings"},
        "security": {k: v for k, v in sec.items() if k != "findings"},
        "observability": {k: v for k, v in obs.items() if k != "findings"},
        "cicd": {k: v for k, v in cicd.items() if k != "findings"},
        "config": {k: v for k, v in cfg.items() if k != "findings"},
        "error_handling": {k: v for k, v in err.items() if k not in ("findings", "per_file")},
        "container": {k: v for k, v in ctr.items() if k != "findings"},
        "readability": {k: v for k, v in read.items() if k not in ("findings", "per_file")},
        "functional": {k: v for k, v in func.items() if k != "findings"},
        "humanization_plan": plan,
        "all_findings": cf + df + ai["findings"] + sec["findings"] + obs["findings"] +
                        cicd["findings"] + cfg["findings"] + err["findings"] +
                        ctr["findings"] + read["findings"] + func["findings"],
    }
    print(json.dumps(out, indent=2, default=str))


def _save_report(project_path, scan, score, ai, sec, obs, cicd, cfg,
                 err, ctr, read, func, all_findings, plan):
    ts = datetime.now().isoformat()
    lines = [
        f"# AI Code Maturity Report — {scan['project_name']}",
        f"",
        f"| | |",
        f"|---|---|",
        f"| **Generated** | {ts} |",
        f"| **Language** | {scan['primary_language']} |",
        f"| **Files** | {scan['total_files']} |",
        f"| **Maturity Level** | {score['maturity_score']}/5.0 — {score['maturity_level_name']} |",
        f"",
        f"## Dimension Scores",
        f"",
        f"| Dimension | Score | Verdict |",
        f"|-----------|-------|---------|",
        f"| AI-Likeness (lower=better) | {100-ai['ai_likeness_score']} | {ai['ai_likeness_label']} |",
        f"| Security | {sec['security_score']} | {sec['verdict']} |",
        f"| Config Hygiene | {cfg['score']} | {cfg['verdict']} |",
        f"| Observability | {obs['overall_score']} | {obs['verdict']} |",
        f"| CI/CD Pipeline | {cicd['score']} | {cicd['verdict']} |",
        f"| Container/Runtime | {ctr['score']} | {ctr['verdict']} |",
        f"| Error Handling | {err['score']} | {err['verdict']} |",
        f"| Code Readability | {read['score']} | {read['verdict']} |",
        f"| Functional/Tests | {func['score']} | {func['verdict']} |",
        f"",
        f"## Security Findings",
        f"",
    ]
    for f in sec["findings"]:
        lines += [
            f"### [{f['severity']}] {f.get('id','')} — {f['message']}",
            f"- **File:** `{f['file']}:{f.get('line','?')}`",
            f"- **Fix:** {f['fix']}",
            f"- **Standard:** {f.get('owasp','')} / {f.get('cwe','')}",
            f"",
        ]

    for domain, findings_list, label in [
        ("Observability", obs["findings"], "Observability Findings"),
        ("CI/CD", cicd["findings"], "CI/CD Findings"),
        ("Config", cfg["findings"], "Config Hygiene Findings"),
        ("Error Handling", err["findings"], "Error Handling Findings"),
        ("Container", ctr["findings"], "Container/Runtime Findings"),
        ("Readability", read["findings"], "Code Readability Findings"),
        ("Functional", func["findings"], "Functional/Test Findings"),
    ]:
        if findings_list:
            lines += [f"## {label}", ""]
            for f in findings_list:
                lines += [
                    f"- **[{f['severity']}]** {f['message']}",
                    f"  - Fix: {f['fix']}",
                ]
            lines += [""]

    lines += ["## Humanization Plan", ""]
    for phase in plan["transformation_plan"]:
        lines.append(f"### {phase['label']} ({phase['estimated_effort']} pts)")
        for item in phase["items"]:
            lines.append(f"- {item['action']}: `{'`, `'.join(item['affected_files'][:3])}`")
    lines += ["", "## Next Steps", ""]
    for i, action in enumerate(score["next_level_actions"], 1):
        lines.append(f"{i}. {action}")

    (Path(project_path) / "acmf_report.md").write_text("\n".join(lines), encoding="utf-8")


# ─── main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(prog="acmf", description="AI Code Maturity Framework v2.0")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("scan", help="Full 10-dimension scan")
    p.add_argument("--path"); p.add_argument("--output", choices=["text","json"], default="text")

    p = sub.add_parser("humanize", help="AI→Human transformation plan")
    p.add_argument("--path")

    p = sub.add_parser("security", help="Security + config vulnerability scan")
    p.add_argument("--path")

    p = sub.add_parser("stabilize", help="Generate non-destructive stabilization patches")
    p.add_argument("--path")
    p.add_argument("--step", choices=["logging","errors","all"], default="all")

    p = sub.add_parser("docs", help="Generate module documentation")
    p.add_argument("--path")

    args = parser.parse_args()
    cmds = {"scan": cmd_scan, "humanize": cmd_humanize, "security": cmd_security,
            "stabilize": cmd_stabilize, "docs": cmd_docs}
    if args.command in cmds:
        cmds[args.command](args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
