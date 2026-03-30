"""
service_registry_checker.py — Checks for service registry and service discovery patterns.

AI-generated microservices hardcode service endpoints instead of using
service discovery. This breaks in ANY multi-environment scenario because:
  - dev DB URL ≠ staging DB URL ≠ prod DB URL
  - Service ports differ between local and containerized
  - Service hostnames differ between Kubernetes namespaces
  - Load balancer hostnames change between environments

Service Registry Patterns (modern):
  1. Kubernetes-native: Service DNS (svc.cluster.local), ConfigMap-backed endpoints
  2. Consul: Agent registration, health TTL, DNS/HTTP catalog
  3. Eureka: Netflix/Spring Cloud service registration
  4. AWS: Service Connect, Cloud Map, ELB target groups
  5. Istio/Envoy: Service mesh VirtualService/DestinationRule
  6. etcd: Key-value backed service endpoint resolution

Dependency Resolution:
  - Connection strings must come from registry/config, not code
  - Dependencies between services should be declared
  - Circuit breakers on all service-to-service calls
  - Retry logic must account for service discovery failures

This checker also verifies:
  - No hardcoded service hostnames (except localhost in dev)
  - Service dependencies are declared (service mesh, Kubernetes labels)
  - Health check URLs use registered service names, not hardcoded IPs
  - Connection pool configuration exists
"""

import re
from pathlib import Path
from typing import Dict, List


# Patterns indicating service registry usage
SERVICE_REGISTRY_PATTERNS = {
    "kubernetes_dns": [
        r'\.svc\.cluster\.local', r'\.svc\.\w+\.local',
        r'KUBERNETES_SERVICE', r'k8s.*service.*name',
    ],
    "consul": [
        r'consul', r'consul\.service', r'ConsulClient',
        r'service.*consul', r'@ConsulService',
    ],
    "eureka": [
        r'eureka', r'EurekaClient', r'@EnableEurekaClient',
        r'spring\.cloud\.discovery', r'DiscoveryClient',
    ],
    "spring_cloud": [
        r'spring\.cloud', r'LoadBalancerClient', r'@LoadBalanced',
        r'FeignClient', r'@FeignClient',
    ],
    "aws_cloud_map": [
        r'cloudmap', r'cloud.map', r'servicediscovery',
        r'aws.*discover', r'ServiceConnect',
    ],
    "istio": [
        r'VirtualService', r'DestinationRule', r'ServiceEntry',
        r'istio', r'envoy.*cluster',
    ],
    "etcd": [
        r'\betcd\b', r'etcd.*client', r'etcdctl',
    ],
    "generic_discovery": [
        r'service.*registry', r'service.*discovery', r'ServiceLocator',
        r'endpoint.*resolution', r'dns.*lookup.*service',
    ],
}

# Hardcoded hostname patterns that bypass service discovery
HARDCODED_HOST_PATTERNS = [
    # IP addresses (not loopback, not private RFC1918 in code context = bad)
    (r'\b(?!127\.)(?!10\.)(?!192\.168\.)(?!172\.(?:1[6-9]|2\d|3[01])\.)(?:\d{1,3}\.){3}\d{1,3}\b',
     "HARDCODED_IP_ADDRESS"),
    # External hostnames in connection strings
    (r'(jdbc|mongodb|redis|amqp|kafka)://[a-zA-Z][a-zA-Z0-9\-]+\.[a-zA-Z]{2,}',
     "HARDCODED_EXTERNAL_SERVICE_URL"),
    # Service names that look like direct host references
    (r'https?://[a-zA-Z][a-zA-Z0-9\-]+\.(internal|corp|svc|service|local)[:\./]',
     "HARDCODED_INTERNAL_HOSTNAME"),
]

# Connection pooling signals
CONNECTION_POOL_PATTERNS = [
    r'pool_size', r'max_connections', r'connection_pool',
    r'HikariCP', r'c3p0', r'DBCP', r'pgbouncer',
    r'redis.*pool', r'connection.*timeout',
    r'min_pool', r'max_pool',
]

# Service dependency declaration patterns
DEPENDENCY_DECLARATION_PATTERNS = [
    r'depends_on:', r'dependsOn:', r'requires:',
    r'ServiceDependency', r'@DependsOn',
    r'initContainers:', r'readinessGates:',
]


class ServiceRegistryChecker:
    """
    Checks for service discovery, service registry patterns, and
    connection dependency management.
    """

    def __init__(self, project_path: str, scan_result: Dict):
        self.project_path = Path(project_path)
        self.scan_result = scan_result
        self.all_content = "\n".join(
            f.get("content", "") for f in scan_result.get("files", []))
        self.findings: List[Dict] = []

    def check(self) -> Dict:
        registry_type = self._detect_registry()
        hardcoded_hosts = self._find_hardcoded_hosts()
        has_connection_pool = self._has_connection_pool()
        has_dep_declaration = self._has_dependency_declaration()
        has_circuit_breaker = self._has_circuit_breaker()

        self._generate_findings(registry_type, hardcoded_hosts,
                                has_connection_pool, has_dep_declaration,
                                has_circuit_breaker)

        score = self._compute_score(registry_type, hardcoded_hosts,
                                    has_connection_pool, has_dep_declaration,
                                    has_circuit_breaker)

        return {
            "score": score,
            "registry_type": registry_type,
            "hardcoded_hosts": hardcoded_hosts[:10],
            "hardcoded_host_count": len(hardcoded_hosts),
            "has_connection_pool": has_connection_pool,
            "has_dependency_declaration": has_dep_declaration,
            "has_circuit_breaker": has_circuit_breaker,
            "findings": self.findings,
            "verdict": self._verdict(score),
        }

    def _detect_registry(self) -> str:
        for registry, patterns in SERVICE_REGISTRY_PATTERNS.items():
            if any(re.search(p, self.all_content, re.IGNORECASE) for p in patterns):
                return registry
        return "NONE"

    def _find_hardcoded_hosts(self) -> List[Dict]:
        found = []
        for file_meta in self.scan_result.get("files", []):
            content = file_meta.get("content", "")
            path = file_meta["path"]
            # Skip test files and env files
            if "test" in path.lower() or ".env" in path or "example" in path.lower():
                continue
            for pattern, category in HARDCODED_HOST_PATTERNS:
                for m in re.finditer(pattern, content, re.IGNORECASE):
                    line_no = content[:m.start()].count("\n") + 1
                    found.append({
                        "file": path, "line": line_no,
                        "value": m.group(0)[:60],
                        "category": category,
                    })
        return found

    def _has_connection_pool(self) -> bool:
        return any(re.search(p, self.all_content, re.IGNORECASE)
                   for p in CONNECTION_POOL_PATTERNS)

    def _has_dependency_declaration(self) -> bool:
        return any(re.search(p, self.all_content, re.IGNORECASE)
                   for p in DEPENDENCY_DECLARATION_PATTERNS)

    def _has_circuit_breaker(self) -> bool:
        patterns = [
            r'pybreaker', r'circuitbreaker', r'CircuitBreaker',
            r'hystrix', r'resilience4j', r'@CircuitBreaker',
            r'OPEN.*state', r'circuit.*open',
        ]
        return any(re.search(p, self.all_content, re.IGNORECASE) for p in patterns)

    def _generate_findings(self, registry_type, hardcoded_hosts,
                           has_pool, has_deps, has_cb):
        if registry_type == "NONE":
            self._add("NO_SERVICE_REGISTRY", "HIGH",
                "No service registry or service discovery pattern detected",
                "Implement service discovery appropriate to your platform:\n"
                "  Kubernetes: Use DNS-based discovery (service.namespace.svc.cluster.local)\n"
                "  AWS: Use Service Connect or Cloud Map\n"
                "  On-prem: Use Consul or etcd\n"
                "All service endpoints must be resolved at runtime, not hardcoded.")

        if hardcoded_hosts:
            self._add("HARDCODED_SERVICE_ENDPOINTS", "CRITICAL",
                f"{len(hardcoded_hosts)} hardcoded service endpoints/IPs found — will break across environments",
                "Extract all hostnames to environment config. Use environment variables or "
                "service registry to resolve endpoints at runtime. Hardcoded IPs break in "
                "dev/staging/prod because addresses differ.")

        if not has_pool:
            self._add("NO_CONNECTION_POOLING", "HIGH",
                "No connection pooling configuration detected",
                "Add connection pool config: min/max connections, timeout, idle timeout. "
                "Without pooling: each request creates a new DB connection — will exhaust "
                "database max connections under load.")

        if not has_deps:
            self._add("NO_DEPENDENCY_DECLARATION", "MEDIUM",
                "Service dependencies not declared — startup order not enforced",
                "Declare service dependencies:\n"
                "  Kubernetes: initContainers or readinessGates\n"
                "  Docker Compose: depends_on with condition: service_healthy\n"
                "Without this, your app starts before its dependencies are ready.")

        if not has_cb:
            self._add("NO_CIRCUIT_BREAKER", "HIGH",
                "No circuit breaker pattern on service-to-service calls",
                "Every call to an external service needs a circuit breaker. "
                "Without it: one slow dependency makes the entire system unresponsive. "
                "Use pybreaker, resilience4j, or Istio-level circuit breaking.")

    def _compute_score(self, registry, hosts, pool, deps, cb) -> float:
        score = 0.0
        if registry != "NONE": score += 35
        if not hosts: score += 25
        elif len(hosts) < 3: score += 10
        if pool: score += 15
        if deps: score += 10
        if cb: score += 15
        return min(100, round(score, 1))

    def _add(self, category: str, severity: str, message: str, fix: str):
        self.findings.append({
            "category": category, "severity": severity,
            "message": message, "fix": fix,
            "source": "SERVICE_REGISTRY_CHECKER"
        })

    def _verdict(self, score: float) -> str:
        if score >= 80: return "✅ SERVICE DISCOVERY IMPLEMENTED"
        if score >= 50: return "⚡ PARTIAL — some endpoints still hardcoded"
        if score >= 20: return "⚠️  RISKY — service endpoints hardcoded"
        return "🚨 NO SERVICE DISCOVERY — will fail between environments"
