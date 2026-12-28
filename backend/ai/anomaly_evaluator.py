"""
Hybrid Anomaly Evaluator.
Combines machine learning (Isolation Forest) with deterministic aerospace rules
to produce verified, non-hallucinated safety assessments.
"""

from typing import Dict, Any, List
from backend.ai.anomaly_detector import IsolationForestAnomalyDetector
from backend.safety.safety_engine import SafetyRuleEngine, Severity, SafetyAlert


class HybridAnomalyEvaluator:
    def __init__(self):
        self.ml_detector = IsolationForestAnomalyDetector()
        self.safety_engine = SafetyRuleEngine()

    def evaluate(self, drone_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes both ML anomaly scoring and deterministic rule validation.
        """
        # 1. Deterministic Rule Check
        rule_alerts = self.safety_engine.evaluate(drone_data)

        # 2. Machine Learning Isolation Forest Score
        ml_is_anomaly, ml_score = self.ml_detector.score(drone_data)

        # 3. Synthesize Severity
        has_critical = any(a.severity == Severity.CRITICAL for a in rule_alerts)
        has_warning = any(a.severity == Severity.WARNING for a in rule_alerts)

        if has_critical:
            overall_severity = Severity.CRITICAL
        elif has_warning or (ml_is_anomaly and ml_score > 0.65):
            overall_severity = Severity.WARNING
        else:
            overall_severity = Severity.NORMAL

        # If ML flagged an outlier but no specific deterministic rule caught it,
        # create a statistical outlier alert
        alerts_list = [a.to_dict() for a in rule_alerts]
        if ml_is_anomaly and not alerts_list:
            alerts_list.append({
                "condition": "STATISTICAL_TELEMETRY_ANOMALY",
                "severity": Severity.WARNING.value,
                "telemetry_snapshot": {"ml_score": ml_score},
                "explanation": f"Multivariate telemetry correlation anomaly detected by Isolation Forest (anomaly score: {ml_score:.2f}). Flight dynamics diverge from nominal distribution.",
                "recommended_response": "Increase operator monitoring, verify sensor inputs, and prepare to hold position.",
            })

        return {
            "severity": overall_severity.value,
            "system_healthy": overall_severity == Severity.NORMAL,
            "ml_anomaly_detected": ml_is_anomaly,
            "ml_anomaly_score": ml_score,
            "alerts": alerts_list,
            "alert_count": len(alerts_list),
            "critical_count": sum(1 for a in alerts_list if a["severity"] == "CRITICAL"),
            "warning_count": sum(1 for a in alerts_list if a["severity"] == "WARNING"),
        }
