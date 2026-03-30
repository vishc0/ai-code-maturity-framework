"""
functional_metrics_checker.py — Checks for functional metrics, test quality,
and code maintainability signals.

Functional metrics are the business-level signals that answer:
  "Is the system doing what it's supposed to do?"
  "How do we know when something breaks business logic?"
  "Can we safely change this code?"

AI-generated code is missing ALL of these:
  - No business event tracking (purchases, signups, conversions)
  - No test coverage (unit, integration, contract tests)
  - No mutation testing signals
  - No performance benchmarks
  - No feature coverage mapping
  - No dependency maintenance signals (pinned versions, renovate/dependabot)
  - No code churn / hotspot signals

Industry Standards:
  - DORA metrics: Deployment frequency, Lead time, MTTR, Change failure rate
  - Test pyramid: Unit (70%) > Integration (20%) > E2E (10%)
  - Code coverage: minimum 70%, target 80%+
  - Mutation testing: validates test quality not just coverage
  - Contract testing: Pact for service boundaries
  - Dependency hygiene: no unpinned deps, no known CVEs
"""

import re
from pathlib import Path
from typing import Dict, List


TEST_FILE_PATTERNS = [
    r'test_\w+\.py', r'\w+_test\.py', r'tests?/.*\.py',
    r'spec/.*\.(js|ts)', r'__tests__/.*\.(js|ts)',
    r'\w+\.test\.(js|ts)', r'\w+\.spec\.(js|ts)',
]

ASSERTION_PATTERNS = [
    r'assert\s+', r'assertEqual\s*\(', r'assertRaises\s*\(',
    r'expect\s*\(', r'should\s*\.',  r'\.to\.(be|equal|throw)',
    r'pytest\.raises', r'assert.*==', r'assert.*is\s',
]

MOCK_PATTERNS = [
    r'unittest\.mock', r'from mock', r'@patch', r'MagicMock',
    r'mocker\.', r'jest\.mock', r'sinon\.',
]

INTEGRATION_TEST_PATTERNS = [
    r'@pytest\.mark\.integration', r'integration_test',
    r'test.*integration', r'@IntegrationTest',
    r'TestClient\s*\(', r'requests\.get.*localhost',
]

CONTRACT_TEST_PATTERNS = [
    r'pact', r'consumer_driven', r'provider_verification',
    r'@pact_provider', r'@consumer',
]

MUTATION_TEST_PATTERNS = [
    r'mutmut', r'cosmic.ray', r'mutpy',
    r'stryker', r'pitest',
]

BUSINESS_EVENT_PATTERNS = [
    r'track_event', r'analytics\.track', r'segment\.track',
    r'mixpanel\.track', r'emit.*event', r'publish.*event',
    r'kafka.*send', r'eventbridge', r'sns.*publish',
    r'business_metric', r'record_conversion',
]

DEPENDENCY_MANAGEMENT_PATTERNS = {
    "pinned_requirements": [
        r'requirements.*\.txt', r'Pipfile\.lock',
        r'poetry\.lock', r'package-lock\.json', r'yarn\.lock',
    ],
    "dependabot": [r'dependabot', r'renovate'],
    "pip_audit": [r'pip.audit', r'safety check', r'snyk test'],
}

DORA_PATTERNS = {
    "deployment_tracking": [r'deployment.*marker', r'deploy.*tag', r'DEPLOYMENT_'],
    "feature_flags": [r'feature.*flag', r'launchdarkly', r'unleash', r'flagsmith'],
    "rollback": [r'rollback', r'canary', r'blue.green', r'ring.*deploy'],
}


class FunctionalMetricsChecker:
    """
    Checks for functional metrics instrumentation, test quality,
    and code maintainability signals.
    """

    def __init__(self, project_path: str, scan_result: Dict):
        self.project_path = Path(project_path)
        self.scan_result = scan_result
        self.all_content = "\n".join(f.get("content", "") for f in scan_result.get("files", []))
        self.findings: List[Dict] = []

    def check(self) -> Dict:
        test_result = self._check_tests()
        business_metrics = self._check_business_metrics()
        deps = self._check_dependency_hygiene()
        dora = self._check_dora_signals()

        score = self._compute_score(test_result, business_metrics, deps, dora)

        return {
            "score": score,
            "tests": test_result,
            "business_metrics": business_metrics,
            "dependencies": deps,
            "dora_signals": dora,
            "findings": self.findings,
            "verdict": self._verdict(score),
        }

    def _check_tests(self) -> Dict:
        files = self.scan_result.get("files", [])
        all_files = [f["path"] for f in files]
        source_files = [f for f in files if f.get("language") == "python"
                        and "test" not in f["path"].lower()]
        test_files = [f for f in files if "test" in f["path"].lower()
                      and f.get("language") == "python"]

        has_unit = bool(test_files)
        has_assertions = self._any_match(ASSERTION_PATTERNS)
        has_mocks = self._any_match(MOCK_PATTERNS)
        has_integration = self._any_match(INTEGRATION_TEST_PATTERNS)
        has_contract = self._any_match(CONTRACT_TEST_PATTERNS)
        has_mutation = self._any_match(MUTATION_TEST_PATTERNS)

        test_ratio = len(test_files) / max(len(source_files), 1)

        if not has_unit:
            self._add("NO_UNIT_TESTS", "CRITICAL",
                "No test files detected — code changes cannot be safely verified",
                "Create tests/ directory. Write unit tests for every public function. "
                "Target: one test file per source module, pytest recommended.")

        elif test_ratio < 0.3:
            self._add("LOW_TEST_COVERAGE_FILES", "HIGH",
                f"Only {len(test_files)} test file(s) for {len(source_files)} source files ({int(test_ratio*100)}% ratio)",
                "Aim for at least 1 test file per source module. Use `pytest --cov` to measure coverage.")

        if has_unit and not has_mocks:
            self._add("NO_MOCKING", "MEDIUM",
                "Tests have no mocking — tests likely hit real external services",
                "Use unittest.mock or pytest-mock to mock DB/HTTP calls. "
                "Tests should run without network access or a live database.")

        if not has_integration:
            self._add("NO_INTEGRATION_TESTS", "MEDIUM",
                "No integration tests detected — service boundaries untested",
                "Add integration tests that test the full stack with a real (test) database. "
                "Tag with @pytest.mark.integration so they can run separately.")

        if not has_contract:
            self._add("NO_CONTRACT_TESTS", "LOW",
                "No consumer-driven contract tests — API breaking changes will not be caught",
                "Use Pact for consumer-driven contract testing between microservices.")

        return {
            "test_files": len(test_files),
            "source_files": len(source_files),
            "test_ratio": round(test_ratio, 2),
            "has_mocks": has_mocks,
            "has_integration": has_integration,
            "has_contract": has_contract,
            "has_mutation": has_mutation,
        }

    def _check_business_metrics(self) -> Dict:
        has_events = self._any_match(BUSINESS_EVENT_PATTERNS)
        if not has_events:
            self._add("NO_BUSINESS_METRICS", "MEDIUM",
                "No business event tracking detected — cannot measure product outcomes",
                "Instrument key business events: purchases, signups, errors from a user perspective. "
                "These differ from technical metrics — they answer 'is the business working?'")
        return {"has_business_events": has_events}

    def _check_dependency_hygiene(self) -> Dict:
        files = self.scan_result.get("files", [])
        paths = [f["path"] for f in files]
        content = self.all_content

        has_lock = any(
            re.search(p, "\n".join(paths), re.IGNORECASE)
            for p in DEPENDENCY_MANAGEMENT_PATTERNS["pinned_requirements"]
        )
        has_auto_update = self._any_match(DEPENDENCY_MANAGEMENT_PATTERNS["dependabot"])
        has_vuln_scan = self._any_match(DEPENDENCY_MANAGEMENT_PATTERNS["pip_audit"])

        if not has_lock:
            self._add("NO_DEPENDENCY_LOCKFILE", "HIGH",
                "No dependency lockfile found — builds are not reproducible, supply chain risk",
                "Use `pip freeze > requirements.txt` or `poetry lock` or `pipenv lock`. "
                "Commit the lockfile. Different environments must use identical package versions.")

        if not has_auto_update:
            self._add("NO_AUTOMATED_DEPENDENCY_UPDATES", "MEDIUM",
                "No automated dependency update tooling (Dependabot/Renovate) detected",
                "Enable Dependabot in .github/dependabot.yml. It auto-creates PRs when "
                "new versions or security patches are available.")

        if not has_vuln_scan:
            self._add("NO_DEPENDENCY_VULN_SCAN", "HIGH",
                "No dependency vulnerability scanning in CI",
                "Run `pip-audit` or `safety check` in CI. Block builds with known CVEs.")

        return {
            "has_lockfile": has_lock,
            "has_auto_updates": has_auto_update,
            "has_vuln_scan": has_vuln_scan,
        }

    def _check_dora_signals(self) -> Dict:
        has_feature_flags = self._any_match(DORA_PATTERNS["feature_flags"])
        has_rollback = self._any_match(DORA_PATTERNS["rollback"])

        if not has_feature_flags:
            self._add("NO_FEATURE_FLAGS", "LOW",
                "No feature flag system detected — all changes are big bang releases",
                "Use LaunchDarkly, Unleash, or simple env-var flags. "
                "Feature flags enable gradual rollout and instant rollback of features without redeployment.")

        return {
            "has_feature_flags": has_feature_flags,
            "has_rollback_strategy": has_rollback,
        }

    def _compute_score(self, tests: Dict, metrics: Dict, deps: Dict, dora: Dict) -> float:
        score = 0.0

        # Tests (40 points)
        if tests["test_files"] > 0:
            score += 15
            ratio = tests["test_ratio"]
            score += min(10, ratio * 30)
        if tests["has_mocks"]: score += 5
        if tests["has_integration"]: score += 7
        if tests["has_contract"]: score += 3

        # Business metrics (15 points)
        if metrics["has_business_events"]: score += 15

        # Dependencies (30 points)
        if deps["has_lockfile"]: score += 15
        if deps["has_auto_updates"]: score += 8
        if deps["has_vuln_scan"]: score += 7

        # DORA (15 points)
        if dora["has_feature_flags"]: score += 8
        if dora["has_rollback_strategy"]: score += 7

        return min(100, round(score, 1))

    def _any_match(self, patterns: List[str]) -> bool:
        return any(re.search(p, self.all_content, re.IGNORECASE) for p in patterns)

    def _add(self, category: str, severity: str, message: str, fix: str):
        self.findings.append({
            "category": category, "severity": severity,
            "message": message, "fix": fix,
            "source": "FUNCTIONAL_METRICS_CHECKER"
        })

    def _verdict(self, score: float) -> str:
        if score >= 75: return "✅ WELL MAINTAINED"
        if score >= 50: return "⚡ PARTIALLY MAINTAINED — test and dependency gaps"
        if score >= 25: return "⚠️  MAINTENANCE RISK — changes are dangerous"
        return "🚨 UNMAINTAINABLE — no tests, no dependency management"
