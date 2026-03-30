"""
observability_checker.py — Checks for industry-standard observability practices.

The Three Pillars of Observability:
  1. LOGS    — Structured, correlated, leveled, with trace context
  2. TRACES  — Distributed tracing with spans, propagation, sampling
  3. METRICS — Business + technical metrics, SLI/SLO instrumentation

AI-generated code is almost entirely dark — it produces no signals at runtime.
This checker detects what's present and what's missing against modern standards
(OpenTelemetry, structured logging, Prometheus, SLO-driven alerting).

Industry Standards Enforced:
  - OpenTelemetry (OTEL) — vendor-neutral instrumentation
  - Structured JSON logging (not plain text)
  - Correlation IDs / trace context propagation
  - Log levels used correctly (DEBUG/INFO/WARNING/ERROR/CRITICAL)
  - Health check endpoints (liveness + readiness)
  - Prometheus-style metrics (counters, histograms, gauges)
  - SLI/SLO instrumentation signals
"""

import re
from typing import Dict, List


# ── Detection patterns ─────────────────────────────────────────────────────────

LOGGING_PATTERNS = {
    "structured_logging": [
        r'structlog', r'python-json-logger', r'pythonjsonlogger',
        r'logging\.Formatter.*json', r'"message":', r'json_format',
    ],
    "log_levels_used": [
        r'logger\.(debug|info|warning|error|critical)\s*\(',
        r'logging\.(debug|info|warning|error|critical)\s*\(',
    ],
    "correlation_id": [
        r'correlation_id', r'request_id', r'trace_id', r'x.request.id',
        r'X-Request-ID', r'X-Correlation-ID',
    ],
    "log_context": [
        r'extra\s*=\s*\{', r'LoggerAdapter', r'contextvars', r'context_var',
    ],
    "plain_print": [r'^\s*print\s*\('],
}

TRACING_PATTERNS = {
    "opentelemetry": [
        r'opentelemetry', r'from opentelemetry', r'import opentelemetry',
        r'OTLPSpanExporter', r'TracerProvider',
    ],
    "jaeger": [r'jaeger', r'jaeger_client', r'JaegerExporter'],
    "zipkin": [r'zipkin', r'ZipkinExporter', r'py_zipkin'],
    "datadog_tracing": [r'ddtrace', r'from ddtrace', r'dd\.tracer'],
    "span_creation": [
        r'tracer\.start_span', r'tracer\.start_as_current_span',
        r'@tracer\.start_as_current_span', r'with tracer\.',
    ],
    "trace_propagation": [
        r'W3CBaggagePropagator', r'TraceContextTextMapPropagator',
        r'inject\(', r'extract\(',
    ],
}

METRICS_PATTERNS = {
    "prometheus": [
        r'prometheus_client', r'from prometheus_client',
        r'Counter\(', r'Histogram\(', r'Gauge\(', r'Summary\(',
        r'REGISTRY', r'start_http_server',
    ],
    "opentelemetry_metrics": [
        r'MeterProvider', r'meter\.create_counter',
        r'meter\.create_histogram', r'meter\.create_gauge',
    ],
    "datadog_metrics": [r'datadog', r'statsd', r'DogStatsd', r'from datadog'],
    "custom_metrics": [
        r'_total\s*=', r'_count\s*=', r'_latency', r'_duration',
        r'request_count', r'error_rate', r'latency_ms',
    ],
    "slo_signals": [
        r'slo', r'sli', r'error_budget', r'burn_rate',
        r'availability', r'latency_p99', r'latency_p95',
    ],
}

HEALTH_CHECK_PATTERNS = {
    "liveness": [
        r'liveness', r'/health/live', r'/livez', r'live.*check',
        r'@app\.route.*health', r'is_alive',
    ],
    "readiness": [
        r'readiness', r'/health/ready', r'/readyz', r'ready.*check',
        r'is_ready', r'startup_probe',
    ],
    "health_generic": [
        r'/health', r'healthcheck', r'health_check',
        r'ping.*endpoint', r'/ping',
    ],
}


class ObservabilityChecker:
    """
    Audits a codebase for observability coverage across logs, traces, and metrics.
    Produces a per-pillar score and actionable gap report.
    """

    def __init__(self, scan_result: Dict):
        self.scan_result = scan_result
        self.all_content = "\n".join(
            f.get("content", "") for f in scan_result.get("files", [])
        )
        self.findings: List[Dict] = []

    def check(self) -> Dict:
        logging_result = self._check_logging()
        tracing_result = self._check_tracing()
        metrics_result = self._check_metrics()
        health_result = self._check_health_checks()

        pillar_scores = {
            "logging": logging_result["score"],
            "tracing": tracing_result["score"],
            "metrics": metrics_result["score"],
            "health_checks": health_result["score"],
        }
        overall = round(sum(pillar_scores.values()) / len(pillar_scores), 1)

        return {
            "overall_score": overall,
            "pillar_scores": pillar_scores,
            "logging": logging_result,
            "tracing": tracing_result,
            "metrics": metrics_result,
            "health_checks": health_result,
            "findings": self.findings,
            "verdict": self._verdict(overall),
            "otel_compliant": tracing_result.get("otel_detected", False),
        }

    def _check_logging(self) -> Dict:
        content = self.all_content
        detected = {}

        detected["structured"] = self._any_match(LOGGING_PATTERNS["structured_logging"], content)
        detected["levels"] = self._any_match(LOGGING_PATTERNS["log_levels_used"], content)
        detected["correlation"] = self._any_match(LOGGING_PATTERNS["correlation_id"], content)
        detected["context"] = self._any_match(LOGGING_PATTERNS["log_context"], content)
        has_print = self._any_match(LOGGING_PATTERNS["plain_print"], content)

        score = 0.0
        if detected["structured"]: score += 35
        elif detected["levels"]: score += 20  # basic logging is partial credit
        if detected["correlation"]: score += 25
        if detected["context"]: score += 20
        if not has_print: score += 20
        else:
            self._add_finding("NO_STRUCTURED_LOGGING", "HIGH",
                "print() used instead of structured logging — no log levels, no context, not parseable",
                "Add structlog or python-json-logger. Every log line should be JSON with trace_id, service, level.")

        if not detected["structured"]:
            self._add_finding("PLAIN_TEXT_LOGGING", "HIGH",
                "Logging is not structured (JSON). Plain text logs cannot be queried in Splunk/DataDog/Loki",
                "Use structlog: `logger.info('event', user_id=uid, amount=amount)` — key=value pairs are searchable.")

        if not detected["correlation"]:
            self._add_finding("NO_CORRELATION_ID", "HIGH",
                "No correlation/request/trace ID in logs — cannot trace a request across services",
                "Inject X-Request-ID at ingress, propagate via contextvars, include in every log line.")

        return {"score": min(100, score), "detected": detected, "has_print_logging": has_print}

    def _check_tracing(self) -> Dict:
        content = self.all_content
        otel = self._any_match(TRACING_PATTERNS["opentelemetry"], content)
        spans = self._any_match(TRACING_PATTERNS["span_creation"], content)
        propagation = self._any_match(TRACING_PATTERNS["trace_propagation"], content)
        other = any(
            self._any_match(TRACING_PATTERNS[k], content)
            for k in ["jaeger", "zipkin", "datadog_tracing"]
        )

        score = 0.0
        if otel: score += 40
        elif other: score += 25
        if spans: score += 35
        if propagation: score += 25

        if not otel and not other:
            self._add_finding("NO_DISTRIBUTED_TRACING", "HIGH",
                "No distributed tracing instrumentation detected",
                "Add OpenTelemetry: `pip install opentelemetry-sdk opentelemetry-exporter-otlp`. "
                "Instrument with @tracer.start_as_current_span decorators on service entry points.")

        if (otel or other) and not propagation:
            self._add_finding("NO_TRACE_PROPAGATION", "MEDIUM",
                "Tracing library present but no context propagation detected",
                "Add W3C TraceContext propagation to inject/extract trace headers across HTTP calls.")

        return {
            "score": min(100, score), "otel_detected": otel,
            "spans_detected": spans, "propagation_detected": propagation
        }

    def _check_metrics(self) -> Dict:
        content = self.all_content
        prometheus = self._any_match(METRICS_PATTERNS["prometheus"], content)
        otel_metrics = self._any_match(METRICS_PATTERNS["opentelemetry_metrics"], content)
        datadog = self._any_match(METRICS_PATTERNS["datadog_metrics"], content)
        custom = self._any_match(METRICS_PATTERNS["custom_metrics"], content)
        slo = self._any_match(METRICS_PATTERNS["slo_signals"], content)

        score = 0.0
        if prometheus or otel_metrics: score += 40
        elif datadog: score += 30
        if custom: score += 30
        if slo: score += 30

        if not prometheus and not otel_metrics and not datadog:
            self._add_finding("NO_METRICS_INSTRUMENTATION", "HIGH",
                "No metrics instrumentation found — system is unobservable",
                "Add Prometheus: `pip install prometheus-client`. Instrument request count, "
                "error rate, and latency as the minimum RED metrics (Rate, Errors, Duration).")

        if not slo:
            self._add_finding("NO_SLO_INSTRUMENTATION", "MEDIUM",
                "No SLI/SLO signals detected — no way to measure service reliability",
                "Define SLOs (e.g., 99.9% availability, p99 < 500ms). Instrument with histograms "
                "to track latency percentiles and error budgets.")

        return {
            "score": min(100, score),
            "prometheus": prometheus, "otel_metrics": otel_metrics,
            "slo_signals": slo
        }

    def _check_health_checks(self) -> Dict:
        content = self.all_content
        liveness = self._any_match(HEALTH_CHECK_PATTERNS["liveness"], content)
        readiness = self._any_match(HEALTH_CHECK_PATTERNS["readiness"], content)
        generic = self._any_match(HEALTH_CHECK_PATTERNS["health_generic"], content)

        score = 0.0
        if liveness: score += 40
        if readiness: score += 40
        elif generic: score += 20
        if liveness and readiness: score += 20  # bonus for both

        if not liveness:
            self._add_finding("NO_LIVENESS_PROBE", "HIGH",
                "No liveness endpoint detected — Kubernetes cannot detect a hung process",
                "Add GET /healthz/live → 200 OK. This endpoint must never check external deps.")

        if not readiness:
            self._add_finding("NO_READINESS_PROBE", "HIGH",
                "No readiness endpoint detected — Kubernetes will route traffic before app is ready",
                "Add GET /healthz/ready → 200 OK when DB/cache connections are established.")

        return {
            "score": min(100, score),
            "liveness": liveness, "readiness": readiness
        }

    def _any_match(self, patterns: List[str], content: str) -> bool:
        return any(re.search(p, content, re.IGNORECASE | re.MULTILINE) for p in patterns)

    def _add_finding(self, category: str, severity: str, message: str, fix: str):
        self.findings.append({
            "category": category, "severity": severity,
            "message": message, "fix": fix,
            "source": "OBSERVABILITY_CHECKER"
        })

    def _verdict(self, score: float) -> str:
        if score >= 80: return "✅ WELL INSTRUMENTED"
        if score >= 50: return "⚡ PARTIALLY INSTRUMENTED — gaps in observability"
        if score >= 20: return "⚠️  POORLY INSTRUMENTED — production incidents will be blind"
        return "🚨 DARK SERVICE — zero observability, cannot safely run in production"
