# AI Code Maturity Framework

> Transform AI-generated code into production-grade, human-maintainable systems — iteratively and non-destructively.

[![Maturity Check](https://github.com/vishc0/ai-code-maturity-framework/actions/workflows/maturity_check.yml/badge.svg)](https://github.com/vishc0/ai-code-maturity-framework/actions)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## The Problem

AI code generation tools (ChatGPT, Copilot, Claude, Cursor) can produce working code in minutes. But "working" is not the same as "production-ready." AI-generated codebases typically ship with:

- ❌ No structured logging — invisible in production
- ❌ No error handling — fails silently under load
- ❌ No input validation — vulnerable to bad data
- ❌ Tight coupling — one change breaks everything
- ❌ God files — hundreds of lines of mixed concerns
- ❌ No tests — behavior is unknown until it breaks

Most refactoring tools assume a clean architecture to start from. AI-generated projects don't have one.

**This framework starts where the AI left off.**

---

## What It Does

```
python cli/ai_maturity_cli.py scan
```

```
AI CODE MATURITY REPORT
────────────────────────────────────────────────────────────
Project:         payment-service
Language:        Python
Files scanned:   128

MATURITY LEVEL
  1.2 / 5.0   Level 1: Detectable Structure
  [██████░░░░░░░░░░░░░░░░░░░░░░░░] 24%

FRAGILITY ASSESSMENT
  Score:  71.5 / 100
  Risk:   HIGH
  Significant instability detected. Prioritize error handling and logging.

FINDINGS

  [HIGH] — 4 issues
    • 37 functions with no error handling
      payment_processor.py
    • Circular dependency: api.py → services.py → api.py
      api.py
    ...

  [MEDIUM] — 9 issues
    • No logging detected in 18 files
    ...

SCORE BREAKDOWN
  Logging coverage               12%
  Error handling coverage        8%
  Docstring coverage             3%
  Test files present             ❌
  CI/CD config present           ❌
  No circular deps               ❌

NEXT ITERATION PLAN
  Step 1: Add structured logging to all modules
  Step 2: Wrap all external calls in try/except blocks
  Step 3: Add input validation to API/entry-point functions
```

---

## The Maturity Model

| Level | Name | Description |
|-------|------|-------------|
| **0** | Prompt Prototype | No architecture. Works in demos only. |
| **1** | Detectable Structure | Modules exist but are inconsistent. |
| **2** | Stabilized System | Error handling, logging, validation added. |
| **3** | Refactor-Safe | Can be changed without breaking behavior. |
| **4** | Maintainable Human Codebase | Clear structure, testable, documented. |
| **5** | Production-Grade Architecture | Scalable, observable, resilient. |

---

## Core Principle: Non-Destructive Improvement

Most tools break AI-generated projects because they assume clean architecture. This framework:

- **Wraps** fragile logic instead of rewriting it
- **Observes** behavior before refactoring
- **Stabilizes** before restructuring
- **Stages** all patches — never overwrites originals

---

## Quick Start

```bash
# Clone into your project's dev dependencies
git clone https://github.com/vishc0/ai-code-maturity-framework.git
cd ai-code-maturity-framework
pip install -r requirements.txt

# Scan your project
python cli/ai_maturity_cli.py scan --path /path/to/your/project

# Generate stabilization patches (staged, not applied)
python cli/ai_maturity_cli.py stabilize --path /path/to/your/project

# Generate module documentation
python cli/ai_maturity_cli.py docs --path /path/to/your/project
```

---

## Commands

### `scan` — Analyze and score your project
```bash
python cli/ai_maturity_cli.py scan
python cli/ai_maturity_cli.py scan --path ./my-service
python cli/ai_maturity_cli.py scan --output json   # machine-readable
```

Produces:
- Terminal maturity report with color-coded findings
- `acmf_report.md` saved to your project root
- Architecture issues, fragility score, next steps

### `stabilize` — Generate non-destructive patches
```bash
python cli/ai_maturity_cli.py stabilize                    # all steps
python cli/ai_maturity_cli.py stabilize --step logging     # logging only
python cli/ai_maturity_cli.py stabilize --step errors      # error wrappers only
```

Patches are written to `.acmf_staging/` — **never applied automatically**.
Review, test, then copy into your codebase when ready.

### `docs` — Auto-generate module documentation
```bash
python cli/ai_maturity_cli.py docs
```

Generates Markdown documentation per module in `docs/modules/` including:
- Function signatures, line counts, error handling status
- Class definitions and method lists
- Import graph per file

---

## Folder Structure

```
ai-code-maturity-framework/
│
├── core/
│   ├── maturity_engine/
│   │   ├── scanner.py              # AST-powered project walker
│   │   ├── complexity_detector.py  # Long functions, god files, missing NFRs
│   │   ├── dependency_mapper.py    # Circular deps, coupling, isolation
│   │   ├── fragility_detector.py   # Weighted risk score (0–100)
│   │   └── maturity_scorer.py      # 0.0–5.0 maturity score
│   │
│   ├── stabilizers/
│   │   ├── logging_injector.py         # Inject structured logging
│   │   └── error_boundary_generator.py # Generate safe wrapper modules
│   │
│   └── documentation_engine/
│       └── module_doc_generator.py  # Auto-generate module Markdown docs
│
├── maturity_model/
│   ├── levels.md            # Full level definitions with signals
│   └── scoring_rules.yaml   # Tunable weights — customize for your org
│
├── cli/
│   └── ai_maturity_cli.py   # Main CLI entry point
│
├── .github/
│   ├── workflows/
│   │   └── maturity_check.yml       # CI gate — fails PRs below Level 1
│   └── PULL_REQUEST_TEMPLATE.md     # Maturity-aware PR checklist
│
├── example_projects/
│   └── messy_ai_project/    # Realistic Level 0 demo project
│
└── setup.py
```

---

## CI Integration

Add a maturity gate to your GitHub Actions pipeline:

```yaml
- name: Run maturity scan
  run: python cli/ai_maturity_cli.py scan --output json > acmf_output.json

- name: Enforce minimum maturity
  run: |
    python -c "
    import json, sys
    data = json.load(open('acmf_output.json'))
    if data['maturity']['maturity_score'] < 1.0:
        print('Maturity below threshold — stabilize before merging.')
        sys.exit(1)
    "
```

A pre-built workflow is included at `.github/workflows/maturity_check.yml`.

---

## Customizing Thresholds

Edit `maturity_model/scoring_rules.yaml` to tune the framework for your organization:

```yaml
complexity:
  long_function_lines: 50        # Your team's function size limit
  god_file_lines: 500            # When a file is "too big"

fragility_weights:
  CIRCULAR_DEPENDENCY: 20        # How much this hurts the score
  MISSING_ERROR_HANDLING: 12

maturity_positive_signals:
  test_files_present: 20         # How much tests improve the score
```

---

## Supported Languages

| Language | Depth |
|----------|-------|
| Python | Deep (AST-based) |
| JavaScript / TypeScript | Heuristic |
| Java | Heuristic |
| Go, Ruby, C#, Rust, C++ | Heuristic |

Deep AST analysis (function-level error handling, docstrings, complexity) is currently Python-only. Contributions for other language AST plugins welcome — see `plugins/`.

---

## Roadmap

- [ ] JavaScript/TypeScript AST plugin
- [ ] Java AST plugin (via tree-sitter)
- [ ] Automatic refactoring suggestion diffs
- [ ] Behavior comparison before/after stabilization
- [ ] Test scaffold generation for fragile functions
- [ ] Architectural drift detection (score regression alerts)
- [ ] VS Code extension
- [ ] AI-powered documentation that stays updated on commit

---

## Contributing

This project welcomes contributions, especially:
- Language plugins (`plugins/`)
- Additional complexity/fragility detectors
- Stabilizer templates for new patterns
- Real-world example projects

See `CONTRIBUTING.md` for guidelines.

---

## License

MIT — use freely in commercial and open-source projects.

---

*Built for engineering teams who use AI to write code and need a systematic path to make it production-ready.*
