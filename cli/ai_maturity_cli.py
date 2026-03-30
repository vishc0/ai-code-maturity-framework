#!/usr/bin/env python3
"""
ai_maturity_cli.py — AI Code Maturity Framework CLI v3.0

Commands:
  scan       Full 13-dimension analysis with comprehensive report
  humanize   AI-to-Human transformation plan
  security   Dedicated security + config scan
  deploy     Deployment pipeline + env config + health check + rollback analysis
  generate   Generate deployment artifacts (health check script, workflows)
  stabilize  Non-destructive code stabilization patches
  docs       Auto-generate module documentation
  report     Re-generate reports from last scan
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
from core.deployment_pipeline.deployment_pipeline import DeploymentPipelineAnalyzer
from core.env_config_validator.env_config_validator import EnvConfigValidator
from core.service_registry_checker.service_registry_checker import ServiceRegistryChecker
from core.deploy_health_checker.deploy_health_checker import DeployHealthChecker
from core.report_generator.report_generator import ReportGenerator

# ── ANSI ───────────────────────────────────────────────────────────────────────
def c(t, code): return f"\033[{code}m{t}\033[0m"
RED     = lambda t: c(t, "31");  YELLOW  = lambda t: c(t, "33")
GREEN   = lambda t: c(t, "32");  CYAN    = lambda t: c(t, "36")
BOLD    = lambda t: c(t, "1");   DIM     = lambda t: c(t, "2")

SEV_COLOR = {"CRITICAL": RED, "HIGH": RED, "MEDIUM": YELLOW, "LOW": DIM}
SCORE_COLOR = lambda s: (GREEN if s >= 70 else (YELLOW if s >= 40 else RED))(str(int(s)))

# ── cmd_scan ───────────────────────────────────────────────────────────────────
def cmd_scan(args):
    project_path = args.path or os.getcwd()
    print(BOLD(f"\n{'='*68}"))
    print(BOLD("  AI CODE MATURITY FRAMEWORK  v3.0  —  FULL SCAN"))
    print(BOLD(f"{'='*68}\n"))

    # Core
    scanner     = ProjectScanner(project_path)
    scan_result = scanner.scan()
    cf          = ComplexityDetector(scan_result).detect()
    df          = DependencyMapper(scan_result).map()["findings"]
    frag        = FragilityDetector(cf, df).assess()
    score       = MaturityScorer(scan_result, cf, df).score()

    # v2 checkers
    ai_r    = AIPatternDetector(scan_result).detect()
    sec_r   = SecurityScanner(scan_result).scan()
    name_r  = NamingAnalyzer(scan_result).analyze()
    obs_r   = ObservabilityChecker(scan_result).check()
    cicd_r  = CICDAnalyzer(project_path, scan_result).analyze()
    cfg_r   = ConfigHygieneChecker(project_path, scan_result).check()
    err_r   = ErrorHandlingAnalyzer(scan_result).analyze()
    ctr_r   = ContainerRuntimeChecker(project_path, scan_result).check()
    read_r  = CodeReadabilityAnalyzer(scan_result).analyze()
    func_r  = FunctionalMetricsChecker(project_path, scan_result).check()

    # v3 checkers (NEW)
    dep_r   = DeploymentPipelineAnalyzer(project_path, scan_result).analyze()
    env_r   = EnvConfigValidator(project_path, scan_result).validate()
    svc_r   = ServiceRegistryChecker(project_path, scan_result).check()
    hlth_r  = DeployHealthChecker(project_path, scan_result).check()
    plan    = Humanizer(scan_result, ai_r["findings"]).plan()

    all_results = {
        "maturity": score, "security": sec_r, "config": cfg_r,
        "env_config": env_r, "deployment_pipeline": dep_r,
        "deploy_health": hlth_r, "service_registry": svc_r,
        "observability": obs_r, "cicd": cicd_r, "container": ctr_r,
        "error_handling": err_r, "readability": read_r,
        "functional": func_r, "ai_patterns": ai_r,
        "naming": name_r,
    }

    if args.output == "json":
        all_results["fragility"] = frag
        for k in all_results:
            if isinstance(all_results[k], dict):
                all_results[k] = {
                    kk: vv for kk, vv in all_results[k].items()
                    if kk not in ("per_file",)
                }
        print(json.dumps(all_results, indent=2, default=str))
        return

    _print_dashboard(scan_result, score, all_results, plan)

    # Generate comprehensive report
    rg = ReportGenerator(scan_result["project_name"], scan_result, all_results)
    paths = rg.generate_all(project_path)

    print(f"\n{BOLD('REPORTS GENERATED:')}")
    for fmt, path in paths.items():
        print(f"  {GREEN('✓')} {fmt:<15} → {path}")
    print()

    # Generate deployment artifacts if missing
    hlth_checker = DeployHealthChecker(project_path, scan_result)
    if not hlth_r["has_auto_rollback"] or not hlth_r["has_health_polling"]:
        sh_path = hlth_checker.generate_health_check_script(
            str(Path(project_path) / "pipeline"))
        wf_path = hlth_checker.generate_deploy_verify_workflow(
            str(Path(project_path) / ".github/workflows"))
        print(f"{BOLD('DEPLOYMENT ARTIFACTS GENERATED:')}")
        print(f"  {GREEN('✓')} Health check script → {sh_path}")
        print(f"  {GREEN('✓')} Deploy workflow     → {wf_path}")
        print()

    print(BOLD(f"{'='*68}\n"))


def _print_dashboard(scan, score, results, plan):
    print(BOLD("AI CODE MATURITY REPORT"))
    print("─" * 68)
    print(f"  Project  : {BOLD(scan['project_name'])}")
    print(f"  Language : {scan['primary_language'].title()}   Files: {scan['total_files']}")
    print(f"  Scanned  : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    # Maturity level
    mat = score["maturity_score"]
    bar = f"[{'█'*int(score['maturity_level']/5*28)}{'░'*(28-int(score['maturity_level']/5*28))}]"
    print(BOLD("MATURITY") + f"  {BOLD(str(mat))} / 5.0   L{score['maturity_level']}: {CYAN(score['maturity_level_name'])}")
    print(f"  {bar} {int(score['maturity_level']/5*100)}%")
    print()

    # Score dashboard table
    print(BOLD("DIMENSION SCORES"))
    print(f"  {'Dimension':<36} {'Score':>5}  Status  Verdict")
    print(f"  {'─'*36} {'─'*5}  {'─'*6}  {'─'*30}")

    dim_map = [
        ("Security",                   "security",            "security_score"),
        ("Config & Secrets",           "config",              "score"),
        ("Env Config Separation",      "env_config",          "score"),
        ("Deployment Pipeline",        "deployment_pipeline", "score"),
        ("Deploy Health & Rollback",   "deploy_health",       "score"),
        ("Service Registry",           "service_registry",    "score"),
        ("Observability (L/T/M)",      "observability",       "overall_score"),
        ("CI/CD Pipeline",             "cicd",                "score"),
        ("Container / Runtime",        "container",           "score"),
        ("Error Handling",             "error_handling",      "score"),
        ("Code Readability",           "readability",         "score"),
        ("Tests & Metrics",            "functional",          "score"),
        ("AI-Likeness (lower=better)", "ai_patterns",         None),
    ]

    for label, key, score_field in dim_map:
        r = results.get(key, {})
        if key == "ai_patterns":
            s = 100 - r.get("ai_likeness_score", 0)
        else:
            s = r.get(score_field) if score_field else None
            if s is None:
                for sf in ("score", "overall_score", "security_score", "consistency_score"):
                    s = r.get(sf)
                    if s is not None: break
        if s is None: continue
        s = round(s, 0)
        status = "🟢" if s >= 70 else ("🟡" if s >= 40 else "🔴")
        verdict = (r.get("verdict", "") or "")[:32]
        print(f"  {label:<36} {SCORE_COLOR(s):>5}  {status}      {DIM(verdict)}")
    print()

    # Critical items
    all_findings = [f for r in results.values() if isinstance(r, dict)
                    for f in r.get("findings", [])]
    critical = [f for f in all_findings if f.get("severity") == "CRITICAL"]
    if critical:
        print(RED(BOLD(f"  🚨 {len(critical)} CRITICAL ISSUE(S) — DO NOT DEPLOY")))
        for f in critical[:5]:
            print(f"     • [{DIM(f.get('source','')[:18])}] {f['message'][:70]}")
            print(f"       {CYAN('→')} {f.get('fix','')[:85]}")
        if len(critical) > 5:
            print(f"     {DIM(f'... +{len(critical)-5} more in acmf_report.md')}")
        print()

    # Quick wins
    if plan.get("quick_wins"):
        print(BOLD("QUICK WINS (1 story point each):"))
        for w in plan["quick_wins"][:4]:
            print(f"  ✦ {w['category']}: {w['message'][:65]}")
        print()

    # Next steps
    print(BOLD("NEXT ITERATION PLAN:"))
    for i, action in enumerate(score["next_level_actions"], 1):
        print(f"  {i}. {action}")
    print()

# ── cmd_deploy ─────────────────────────────────────────────────────────────────
def cmd_deploy(args):
    project_path = args.path or os.getcwd()
    print(BOLD(f"\n{'='*68}"))
    print(BOLD("  AI CODE MATURITY FRAMEWORK — DEPLOYMENT ANALYSIS"))
    print(BOLD(f"{'='*68}\n"))

    scanner     = ProjectScanner(project_path)
    scan_result = scanner.scan()

    dep_r  = DeploymentPipelineAnalyzer(project_path, scan_result).analyze()
    env_r  = EnvConfigValidator(project_path, scan_result).validate()
    svc_r  = ServiceRegistryChecker(project_path, scan_result).check()
    hlth_r = DeployHealthChecker(project_path, scan_result).check()

    dims = [
        ("Deployment Pipeline",      dep_r),
        ("Env Config Separation",    env_r),
        ("Service Registry",         svc_r),
        ("Deploy Health & Rollback", hlth_r),
    ]

    for label, r in dims:
        s = round(r.get("score", 0))
        status = "🟢" if s >= 70 else ("🟡" if s >= 40 else "🔴")
        print(f"  {status} {label:<30} {SCORE_COLOR(s):>5} — {DIM((r.get('verdict',''))[:40])}")
    print()

    # Findings
    for label, r in dims:
        findings = r.get("findings", [])
        if not findings: continue
        print(BOLD(f"  {label}:"))
        for f in sorted(findings, key=lambda x: {"CRITICAL":0,"HIGH":1,"MEDIUM":2,"LOW":3}.get(x["severity"],3)):
            col = SEV_COLOR[f["severity"]]
            sev_label = f["severity"]
            print(f"    {col('['+sev_label+']')} {f['message'][:72]}")
            print(f"           {CYAN('→')} {f.get('fix','')[:90]}")
        print()

    # Environments detected
    envs = dep_r.get("environments_detected", [])
    if envs:
        print(BOLD("  ENVIRONMENTS DETECTED:"))
        for env in envs:
            checks = [
                ("HC", env.get("health_check")),
                ("Smoke", env.get("smoke_test")),
                ("Rollback", env.get("rollback")),
                ("Approval", env.get("approval_gate")),
                ("ConfigVal", env.get("config_validation")),
            ]
            status_str = "  ".join(
                f"{GREEN(n)}" if v else f"{RED(n)}"
                for n, v in checks
            )
            print(f"    [{env['tier'].upper():8}] {env['name']:<12} {status_str}")
        print()

    # Config drift
    drift = env_r.get("config_drift", {})
    if drift.get("identical_critical_keys"):
        print(RED(BOLD("  ⚠️  CONFIG DRIFT: staging and prod share identical critical values:")))
        for key in drift["identical_critical_keys"][:5]:
            print(f"    • {key}")
        print()

# ── cmd_generate ───────────────────────────────────────────────────────────────
def cmd_generate(args):
    project_path = args.path or os.getcwd()
    print(BOLD(f"\n{'='*68}"))
    print(BOLD("  AI CODE MATURITY FRAMEWORK — GENERATE ARTIFACTS"))
    print(BOLD(f"{'='*68}\n"))

    scanner     = ProjectScanner(project_path)
    scan_result = scanner.scan()
    hlth        = DeployHealthChecker(project_path, scan_result)

    generated = []

    if args.health_check or args.all:
        sh = hlth.generate_health_check_script(str(Path(project_path) / "pipeline"))
        generated.append(("Health check script", sh))

    if args.workflow or args.all:
        wf = hlth.generate_deploy_verify_workflow(
            str(Path(project_path) / ".github/workflows"))
        generated.append(("Deploy+Verify+Rollback workflow", wf))

    if args.env_config or args.all:
        # Generate Helm values templates
        helm_dir = Path(project_path) / "helm"
        helm_dir.mkdir(exist_ok=True)
        for env in ["dev", "staging", "prod"]:
            p = helm_dir / f"values-{env}.yaml"
            if not p.exists():
                p.write_text(_helm_values_template(env), encoding="utf-8")
                generated.append((f"Helm values-{env}.yaml", str(p)))

    for label, path in generated:
        print(f"  {GREEN('✓')} {label:<40} → {path}")

    if not generated:
        print(DIM("  No artifacts generated. Use --all, --health-check, --workflow, or --env-config"))
    print()

def _helm_values_template(env: str) -> str:
    is_prod = env == "prod"
    return f"""# values-{env}.yaml — Generated by AI Code Maturity Framework
# Environment: {env.upper()}
# Review and populate all values before deploying.

# ── Service ────────────────────────────────────────────────────────────────────
service:
  environment: {env}
  replicaCount: {3 if is_prod else 1}
  logLevel: {"WARN" if is_prod else "DEBUG" if env == "dev" else "INFO"}

# ── Database ────────────────────────────────────────────────────────────────────
database:
  host: {"db.prod.internal" if is_prod else f"db-{env}.internal"}
  name: {"myapp_prod" if is_prod else f"myapp_{env}"}
  port: 5432
  # password: loaded from Kubernetes Secret (do NOT put here)

# ── External APIs ───────────────────────────────────────────────────────────────
stripe:
  apiUrl: {"https://api.stripe.com/v1" if is_prod else "https://api.stripe.com/v1"}
  # apiKey: loaded from Kubernetes Secret

# ── Feature flags ────────────────────────────────────────────────────────────────
features:
  newCheckout: {str(not is_prod).lower()}
  maintenanceMode: false

# ── Resource limits ──────────────────────────────────────────────────────────────
resources:
  requests:
    cpu: {"250m" if not is_prod else "500m"}
    memory: {"256Mi" if not is_prod else "512Mi"}
  limits:
    cpu: {"500m" if not is_prod else "1000m"}
    memory: {"512Mi" if not is_prod else "1Gi"}

# ── Ingress ─────────────────────────────────────────────────────────────────────
ingress:
  host: {"myapp.com" if is_prod else f"{env}.myapp.com"}
  tlsEnabled: {str(is_prod).lower()}
"""

# ── cmd_stabilize, cmd_docs, cmd_humanize, cmd_security (unchanged wrappers) ───
def cmd_stabilize(args):
    project_path = args.path or os.getcwd()
    step = args.step or "all"
    print(BOLD(f"\n  STABILIZE [{step.upper()}]\n"))
    scan_result = ProjectScanner(project_path).scan()
    python_files = [os.path.join(project_path, f["path"])
                    for f in scan_result["files"] if f["language"] == "python"]
    if step in ("logging", "all"):
        inj = LoggingInjector(output_dir=".acmf_staging/logging")
        for fp in python_files: inj.inject(fp)
        print(GREEN("  ✓ Logging patches → .acmf_staging/logging/"))
    if step in ("errors", "all"):
        gen = ErrorBoundaryGenerator(output_dir=".acmf_staging/error_boundaries")
        for fp in python_files: gen.generate(fp)
        print(GREEN("  ✓ Error boundaries → .acmf_staging/error_boundaries/\n"))

def cmd_docs(args):
    project_path = args.path or os.getcwd()
    scan_result = ProjectScanner(project_path).scan()
    created = ModuleDocGenerator(output_dir=str(Path(project_path)/"docs"/"modules")).generate_all(scan_result)
    print(GREEN(f"\n✅ Generated {len(created)} module docs\n"))

def cmd_humanize(args):
    project_path = args.path or os.getcwd()
    scan_result  = ProjectScanner(project_path).scan()
    ai_result    = AIPatternDetector(scan_result).detect()
    humanizer    = Humanizer(scan_result, ai_result["findings"])
    plan         = humanizer.plan()
    humanizer.generate_config_boilerplate()
    for fm in scan_result["files"]:
        if fm["language"] == "python":
            humanizer.generate_annotated_source(fm["path"])
    print(f"\n  AI-Likeness: {ai_result['ai_likeness_score']}/100 — {ai_result['ai_likeness_label']}")
    print(f"  Effort: {plan['total_estimated_effort_points']} story points")
    print(f"  Quick wins: {len(plan['quick_wins'])}")
    print(GREEN("\n✅ Artifacts → .acmf_staging/humanizer/\n"))

def cmd_security(args):
    project_path = args.path or os.getcwd()
    scan_result  = ProjectScanner(project_path).scan()
    sec = SecurityScanner(scan_result).scan()
    cfg = ConfigHygieneChecker(project_path, scan_result).check()
    v = sec["verdict"]
    vc = RED if "BLOCKED" in v or "RISK" in v else (YELLOW if "REVIEW" in v else GREEN)
    print(f"\n  {BOLD('Security:')} {vc(v)}")
    print(f"  Score: {BOLD(str(sec['security_score']))} / 100   Config: {BOLD(str(cfg['score']))} / 100\n")
    for f in sorted(sec["findings"] + cfg["findings"],
                    key=lambda x: {"CRITICAL":0,"HIGH":1,"MEDIUM":2,"LOW":3}.get(x.get("severity","LOW"),3)):
        sev = f["severity"]
        print(f"  {SEV_COLOR[sev]('['+sev+']')} {f.get('id','')}{f['message'][:65]}")
        if f.get("fix"): print(f"    {CYAN('→')} {f['fix'][:90]}")
    print()

# ── main ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(prog="acmf",
        description="AI Code Maturity Framework v3.0")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("scan", help="Full 13-dimension analysis + comprehensive report")
    p.add_argument("--path"); p.add_argument("--output", choices=["text","json"], default="text")

    p = sub.add_parser("deploy", help="Deployment pipeline + env config + health check analysis")
    p.add_argument("--path")

    p = sub.add_parser("generate", help="Generate deployment artifacts")
    p.add_argument("--path")
    p.add_argument("--health-check", action="store_true")
    p.add_argument("--workflow", action="store_true")
    p.add_argument("--env-config", action="store_true")
    p.add_argument("--all", action="store_true")

    p = sub.add_parser("security", help="Security + config scan")
    p.add_argument("--path")

    p = sub.add_parser("humanize", help="AI-to-Human transformation plan")
    p.add_argument("--path")

    p = sub.add_parser("stabilize", help="Non-destructive code stabilization patches")
    p.add_argument("--path")
    p.add_argument("--step", choices=["logging","errors","all"], default="all")

    p = sub.add_parser("docs", help="Auto-generate module documentation")
    p.add_argument("--path")

    args = parser.parse_args()
    cmds = {
        "scan": cmd_scan, "deploy": cmd_deploy, "generate": cmd_generate,
        "security": cmd_security, "humanize": cmd_humanize,
        "stabilize": cmd_stabilize, "docs": cmd_docs,
    }
    if args.command in cmds:
        cmds[args.command](args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
