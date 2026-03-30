# Industry Standards Reference

> This document maps each check in the AI Code Maturity Framework to its
> authoritative industry standard. Use this when explaining findings to
> stakeholders or building compliance reports.

---

## 1. Configuration Management

| Standard | Authority | What It Requires |
|----------|-----------|------------------|
| 12-Factor App — Config | Heroku / Adam Wiggins | Config in env vars, not code. Strict code/config separation. |
| NIST SP 800-53 — CM-6 | NIST | Configuration settings documented, reviewed, and enforced. |
| CIS Controls v8 — 4.1 | CIS | Establish and maintain secure configs for all assets. |
| OWASP ASVS — V14 | OWASP | Configuration verification, secrets management, dependency pinning. |

**Framework check:** `config_hygiene_checker.py`

---

## 2. Secrets Management

| Standard | Authority | What It Requires |
|----------|-----------|------------------|
| OWASP Top 10 — A07 | OWASP | No hardcoded credentials anywhere in source or containers. |
| CWE-798 | MITRE | Use of hardcoded credentials. |
| NIST SP 800-57 | NIST | Proper key management lifecycle. |
| SOC 2 — CC6.1 | AICPA | Logical access controls including credential management. |

**Framework check:** `security_scanner.py`, `config_hygiene_checker.py`

---

## 3. CI/CD Pipeline Security

| Standard | Authority | What It Requires |
|----------|-----------|------------------|
| SLSA Supply Chain Levels | Google / OpenSSF | Build integrity, provenance, tamper-resistance. |
| OWASP DevSecOps | OWASP | Security gates in every pipeline stage. |
| NIST SP 800-204D | NIST | DevSecOps: SAST, DAST, SCA in pipelines. |
| OpenSSF Scorecard | OpenSSF | Branch protection, SAST, dependency updates, signed artifacts. |

**Framework check:** `cicd_analyzer.py`

---

## 4. Container & Runtime Security

| Standard | Authority | What It Requires |
|----------|-----------|------------------|
| CIS Docker Benchmark | CIS | Non-root users, no privilege escalation, resource limits. |
| CIS Kubernetes Benchmark | CIS | Pod security, network policies, RBAC, secrets management. |
| NIST SP 800-190 | NIST | Container image security, runtime protection. |
| Pod Security Standards (Restricted) | Kubernetes | runAsNonRoot, readOnlyRootFilesystem, no privilege escalation. |
| Docker Official Best Practices | Docker | Multi-stage builds, minimal base images, .dockerignore. |

**Framework check:** `container_runtime_checker.py`

---

## 5. Observability & Telemetry

| Standard | Authority | What It Requires |
|----------|-----------|------------------|
| OpenTelemetry Specification | CNCF | Vendor-neutral traces, metrics, logs with context propagation. |
| Google SRE Book — SLO/SLI | Google | Error budgets, burn rates, availability targets. |
| CNCF Observability Whitepaper | CNCF | Logs + Traces + Metrics as three pillars. |
| W3C TraceContext | W3C | Distributed trace propagation standard (traceparent header). |
| Prometheus Exposition Format | CNCF | Metrics format for /metrics endpoint scraping. |

**Framework check:** `observability_checker.py`

**Minimum viable observability (3 pillars):**
- **Logs:** Structured JSON, log levels, correlation IDs, trace context
- **Traces:** OpenTelemetry spans on all service entry points and external calls
- **Metrics:** RED metrics (Rate, Errors, Duration) + USE metrics (Utilization, Saturation, Errors)

---

## 6. Error Handling

| Standard | Authority | What It Requires |
|----------|-----------|------------------|
| SRE Reliability Principles | Google | Graceful degradation, circuit breakers, retry with backoff. |
| Resilience4j / Polly Patterns | Community | Circuit breaker, retry, bulkhead, timeout, fallback. |
| CAP Theorem Implications | Brewer | Systems must handle network partitions — silent failures are unacceptable. |
| OWASP ASVS — V7 | OWASP | Error handling and logging verification requirements. |

**Framework check:** `error_handling_analyzer.py`

**Required patterns:**
- Specific exception types (never bare `except:`)
- `exc_info=True` in all error logs
- Retry with exponential backoff for transient failures (tenacity)
- Circuit breaker for downstream dependencies
- Custom exception hierarchy aligned to domain

---

## 7. Code Quality & Readability

| Standard | Authority | What It Requires |
|----------|-----------|------------------|
| Clean Code | Robert Martin | Functions do one thing, meaningful names, no surprises. |
| Cognitive Complexity | SonarSource | Complexity < 15 per function (target < 8). |
| PEP 8 (Python) | Python | Style guide for Python code. |
| Google Style Guides | Google | Language-specific style standards. |
| IEEE 1012 | IEEE | Software verification and validation. |

**Framework check:** `code_readability_analyzer.py`, `naming_analyzer.py`

---

## 8. Testing Standards

| Standard | Authority | What It Requires |
|----------|-----------|------------------|
| Test Pyramid | Martin Fowler | Unit (70%) > Integration (20%) > E2E (10%). |
| OWASP ASVS — V15 | OWASP | Business logic testing requirements. |
| TDD / BDD | Kent Beck / Dan North | Test-first or behavior-driven development. |
| Pact Contract Testing | Pact Foundation | Consumer-driven contract tests for service boundaries. |
| Mutation Testing | Industry | Tests must detect mutations (stryker, mutmut). |

**Framework check:** `functional_metrics_checker.py`

---

## 9. Dependency Management

| Standard | Authority | What It Requires |
|----------|-----------|------------------|
| OWASP Top 10 — A06 | OWASP | Vulnerable and outdated components must be tracked and patched. |
| SLSA Supply Chain | OpenSSF | Dependency provenance and integrity verification. |
| CycloneDX / SPDX (SBOM) | OWASP / Linux Foundation | Software Bill of Materials for audit and compliance. |
| NVD CVE Database | NIST | CVE tracking and remediation SLAs. |

**Framework check:** `functional_metrics_checker.py`, `cicd_analyzer.py`

---

## 10. DORA Metrics (Engineering Performance)

| Metric | Elite Target | What It Measures |
|--------|-------------|------------------|
| Deployment Frequency | Multiple/day | How often you ship |
| Lead Time for Changes | < 1 hour | Speed from commit to production |
| Change Failure Rate | < 5% | Quality of what you ship |
| Mean Time to Recovery | < 1 hour | How fast you recover from incidents |

These are not detected by static analysis but are enabled by:
- Feature flags (decouple deploy from release)
- Automated CI/CD pipeline
- Rollback capability
- Observability (MTTR depends on detection speed)

---

## Gap Summary: AI Code vs Industry Standards

| Dimension | Typical AI Code | Industry Standard | Framework Detection |
|-----------|----------------|-------------------|---------------------|
| Secrets | Hardcoded in source | Secrets manager / env vars | ✅ |
| CI/CD | None | Full pipeline with security gates | ✅ |
| Container | No Dockerfile or unsafe | CIS hardened, non-root, limits | ✅ |
| Observability | print() statements | OTEL traces + structured logs + Prometheus | ✅ |
| Error handling | bare `except: pass` | Retry + circuit breaker + typed exceptions | ✅ |
| Testing | None | 70%+ coverage, mocks, integration, contract | ✅ |
| Config | Constants in code | 12-factor, property files, validated at startup | ✅ |
| Readability | Dense, no docs | Cognitive complexity < 8, 100% docstrings | ✅ |
| Dependencies | Unpinned | Lockfile + Dependabot + CVE scanning | ✅ |
| Business metrics | None | Event tracking, SLO instrumentation | ✅ |

*This framework detects gaps in all 10 dimensions in a single `scan` command.*
