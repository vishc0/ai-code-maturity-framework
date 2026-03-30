"""
fragility_detector.py — Computes an overall fragility score and risk profile
based on combined findings from complexity and dependency analysis.
"""

from typing import Dict, List


FRAGILITY_WEIGHTS = {
    "CIRCULAR_DEPENDENCY": 20,
    "HIGH_FAN_IN": 15,
    "MISSING_ERROR_HANDLING": 12,
    "GOD_FILE": 10,
    "LONG_FUNCTION": 8,
    "NO_LOGGING": 6,
    "HIGH_FUNCTION_DENSITY": 5,
    "MISSING_DOCSTRINGS": 2,
    "ISOLATED_MODULE": 1,
}

RISK_THRESHOLDS = {
    "CRITICAL": 80,
    "HIGH": 55,
    "MEDIUM": 30,
    "LOW": 0,
}


class FragilityDetector:
    """
    Aggregates all findings and produces a single fragility score (0-100)
    plus a risk tier and human-readable risk narrative.
    """

    def __init__(self, complexity_findings: List[Dict], dependency_findings: List[Dict]):
        self.all_findings = complexity_findings + dependency_findings

    def assess(self) -> Dict:
        raw_score = 0
        category_hits: Dict[str, int] = {}

        for finding in self.all_findings:
            category = finding.get("category", "UNKNOWN")
            severity = finding.get("severity", "LOW")

            base_weight = FRAGILITY_WEIGHTS.get(category, 3)
            severity_multiplier = {"HIGH": 1.5, "MEDIUM": 1.0, "LOW": 0.5}.get(severity, 1.0)

            raw_score += base_weight * severity_multiplier
            category_hits[category] = category_hits.get(category, 0) + 1

        # Normalize to 0-100
        normalized = min(100, raw_score)
        risk_tier = self._risk_tier(normalized)

        return {
            "fragility_score": round(normalized, 1),
            "risk_tier": risk_tier,
            "risk_narrative": self._narrative(risk_tier, category_hits),
            "top_risk_categories": sorted(
                category_hits.items(), key=lambda x: x[1], reverse=True
            )[:5],
            "total_findings": len(self.all_findings),
        }

    def _risk_tier(self, score: float) -> str:
        for tier, threshold in RISK_THRESHOLDS.items():
            if score >= threshold:
                return tier
        return "LOW"

    def _narrative(self, risk_tier: str, hits: Dict[str, int]) -> str:
        narratives = {
            "CRITICAL": (
                "This codebase is in a fragile state. It will likely fail under load, "
                "code changes, or team handoff. Immediate stabilization required before "
                "any new feature work."
            ),
            "HIGH": (
                "Significant instability detected. The system can function under normal "
                "conditions but is vulnerable to cascading failures. Prioritize error "
                "handling and logging before the next release."
            ),
            "MEDIUM": (
                "Moderate fragility. Core structure exists but non-functional requirements "
                "are incomplete. Address the top findings to reach a maintainable baseline."
            ),
            "LOW": (
                "The codebase shows reasonable stability. Focus on documentation and "
                "test coverage to reach full production-readiness."
            ),
        }
        return narratives.get(risk_tier, "")
