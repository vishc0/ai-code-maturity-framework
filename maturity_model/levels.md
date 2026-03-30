# AI Code Maturity Model — Level Definitions

> This maturity model is purpose-built for AI-generated codebases.
> Unlike traditional clean-code rubrics, it accounts for the specific failure
> modes of code produced by language models: missing non-functionals,
> shallow architecture, and no operational readiness.

---

## Level 0 — Prompt Prototype

**Score range:** 0 – 14

**Characteristics:**
- Code was generated in one or a few prompts with no iterative refinement
- No consistent module structure
- All logic concentrated in a few large files or functions
- No error handling, logging, or input validation
- Works in a single happy-path demo, fails under any variation
- Not safe to deploy, not safe to hand to another developer

**Typical signals:**
- Files > 300 lines with no class structure
- 0% error handling coverage
- 0 logging statements
- No tests

**What to do:**
Move to Level 1 by organizing code into modules and adding a consistent naming convention.

---

## Level 1 — Detectable Structure

**Score range:** 15 – 31

**Characteristics:**
- Code is split into multiple files/modules
- Some naming conventions exist but are inconsistently applied
- Some functions are short and focused; others are still bloated
- Error handling exists in a few places but is not systematic
- No logging or primitive print-based debugging only

**Typical signals:**
- Modules exist but business logic leaks across layers
- Inconsistent naming (camelCase + snake_case mixed)
- Some try/except blocks but catching bare `Exception` everywhere

**What to do:**
Move to Level 2 by adding structured logging, systematic error handling,
and basic input validation to all API entry points.

---

## Level 2 — Stabilized System

**Score range:** 32 – 51

**Characteristics:**
- Structured logging is present in most modules
- Error handling is consistent at API/entry-point boundaries
- Input validation exists for external inputs
- Basic configuration management (not hardcoded values)
- System can survive unexpected inputs without crashing

**Typical signals:**
- Logger configured per module
- Request validation middleware or decorator patterns present
- Config loaded from environment variables or config files

**What to do:**
Move to Level 3 by decoupling layers (API, service, data), breaking up god files,
and beginning to add unit tests.

---

## Level 3 — Refactor-Safe

**Score range:** 52 – 71

**Characteristics:**
- Code can be changed without unexpected side effects
- Clear separation between API layer, business logic, and data access
- No circular dependencies
- Unit tests exist for core business logic (>30% coverage)
- Dependency injection or at least clear dependency boundaries

**Typical signals:**
- Service layer separated from controller/handler layer
- Repository pattern or clear data access abstraction
- Functions are short (< 50 lines) and focused
- Tests can be run without external services

**What to do:**
Move to Level 4 by reaching 60%+ test coverage, adding comprehensive
docstrings, and producing architecture documentation.

---

## Level 4 — Maintainable Human Codebase

**Score range:** 72 – 89

**Characteristics:**
- A new developer can understand the codebase in < 2 hours
- 60%+ test coverage with meaningful assertions
- All public APIs and modules are documented
- Architecture diagram exists and is accurate
- Code review is possible without tribal knowledge
- CI/CD pipeline runs on every PR

**Typical signals:**
- README accurately describes the system
- Generated or maintained architecture diagrams
- PRs have automated quality gates
- Docstrings on all public functions and classes

**What to do:**
Move to Level 5 by adding health checks, distributed tracing,
runbooks, and SLO/SLI definitions.

---

## Level 5 — Production-Grade Architecture

**Score range:** 90 – 100

**Characteristics:**
- System is observable: metrics, logs, traces correlated
- Health checks and readiness probes defined
- SLOs defined and monitored
- Runbooks exist for known failure modes
- Zero-downtime deployment strategy in place
- On-call rotation can operate the system without the original authors
- Dependency versions are pinned and security-scanned

**Typical signals:**
- OpenTelemetry or equivalent instrumentation
- Grafana/Datadog dashboards with SLO burn rate alerts
- Chaos engineering or fault injection tests
- Feature flags for gradual rollout
- Disaster recovery tested regularly

---

## Using This Model

The maturity level is computed automatically by `maturity_scorer.py` based on
static analysis signals. It is a **starting point for conversation**, not a
compliance checklist. Use the level to:

1. Communicate risk to stakeholders ("this is Level 1 — not safe to release")
2. Prioritize stabilization work
3. Track improvement across sprints
4. Define a "done" criteria for AI-generated features before merging

---

*This model is intentionally opinionated about AI-generated code patterns.
Contributions welcome — see CONTRIBUTING.md.*
