"""
Unit tests for AI Anomaly Detection and Deterministic Safety Engine.
"""

import pytest
from backend.ai.anomaly_detector import IsolationForestAnomalyDetector
from backend.safety.safety_engine import SafetyRuleEngine, Severity
from backend.ai.anomaly_evaluator import HybridAnomalyEvaluator


def test_isolation_forest_ml_detector():
    detector = IsolationForestAnomalyDetector(random_state=42)
    assert detector.is_trained is True

    # Nominal flight telemetry
    nominal_drone = {
        "battery_voltage": 15.6,
        "battery_percentage": 75.0,
        "z": 35.0,
        "horizontal_speed": 6.5,
        "vz": 0.2,
        "ax": 0.5,
        "ay": 0.2,
        "az": 0.1,
        "gps_hdop": 1.0,
        "comm_rssi_dbm": -55.0,
    }
    is_anomaly, score = detector.score(nominal_drone)
    # Nominal should have low anomaly score
    assert score < 0.65

    # Extreme outlier telemetry (abnormal plunge, high G-force, low voltage)
    extreme_drone = {
        "battery_voltage": 11.2,
        "battery_percentage": 8.0,
        "z": 80.0,
        "horizontal_speed": 28.0,
        "vz": -9.5,
        "ax": 12.0,
        "ay": 10.0,
        "az": -8.0,
        "gps_hdop": 12.0,
        "comm_rssi_dbm": -115.0,
    }
    is_anomaly_ext, score_ext = detector.score(extreme_drone)
    assert is_anomaly_ext is True
    assert score_ext > score


def test_deterministic_safety_rules_battery():
    engine = SafetyRuleEngine()

    # Normal battery
    normal_data = {"battery_percentage": 80.0, "battery_voltage": 15.8, "z": 30.0, "vz": 0.0}
    alerts = engine.evaluate(normal_data)
    assert len(alerts) == 0

    # Warning battery (22%)
    warn_data = {"battery_percentage": 22.0, "battery_voltage": 14.1, "z": 30.0, "vz": 0.0}
    alerts = engine.evaluate(warn_data)
    assert any(a.condition == "LOW_BATTERY_WARNING" and a.severity == Severity.WARNING for a in alerts)

    # Critical battery (9%)
    crit_data = {"battery_percentage": 9.0, "battery_voltage": 13.1, "z": 30.0, "vz": 0.0}
    alerts = engine.evaluate(crit_data)
    assert any(a.condition == "CRITICAL_BATTERY_EXHAUSTION" and a.severity == Severity.CRITICAL for a in alerts)


def test_deterministic_safety_rules_altitude_descent():
    engine = SafetyRuleEngine()

    # Rapid uncommanded descent
    sink_data = {
        "flight_mode": "WAYPOINT_NAV",
        "z": 45.0,
        "vz": -4.2,  # > 3.5 m/s sink limit
        "battery_percentage": 80.0,
        "battery_voltage": 15.5,
    }
    alerts = engine.evaluate(sink_data)
    assert any(a.condition == "UNCONTROLLED_DESCENT_RATE" and a.severity == Severity.CRITICAL for a in alerts)


def test_deterministic_safety_rules_gps_and_comm():
    engine = SafetyRuleEngine()

    # GPS Failure
    gps_fail_data = {
        "gps_status": "NO_FIX",
        "gps_satellites": 0,
        "gps_hdop": 99.0,
        "battery_percentage": 80.0,
        "battery_voltage": 15.5,
    }
    alerts = engine.evaluate(gps_fail_data)
    assert any(a.condition == "GPS_LOCK_LOST" and a.severity == Severity.CRITICAL for a in alerts)

    # Comm Loss
    comm_fail_data = {
        "comm_connected": False,
        "comm_rssi_dbm": -115.0,
        "battery_percentage": 80.0,
        "battery_voltage": 15.5,
    }
    alerts = engine.evaluate(comm_fail_data)
    assert any(a.condition == "COMMUNICATION_LINK_LOST" and a.severity == Severity.CRITICAL for a in alerts)


def test_hybrid_evaluator_severity_synthesis():
    evaluator = HybridAnomalyEvaluator()

    # Clean state
    clean = {
        "battery_voltage": 15.8,
        "battery_percentage": 85.0,
        "z": 30.0,
        "vz": 0.0,
        "horizontal_speed": 5.0,
        "gps_status": "FIX_3D",
        "gps_satellites": 12,
        "gps_hdop": 1.0,
        "comm_connected": True,
        "comm_rssi_dbm": -50.0,
    }
    res_clean = evaluator.evaluate(clean)
    assert res_clean["severity"] == "NORMAL"
    assert res_clean["system_healthy"] is True

    # Low battery warning
    warn = dict(clean)
    warn["battery_percentage"] = 20.0
    warn["battery_voltage"] = 14.1
    res_warn = evaluator.evaluate(warn)
    assert res_warn["severity"] == "WARNING"
    assert res_warn["warning_count"] >= 1

    # Critical GPS failure
    crit = dict(clean)
    crit["gps_status"] = "NO_FIX"
    crit["gps_satellites"] = 0
    res_crit = evaluator.evaluate(crit)
    assert res_crit["severity"] == "CRITICAL"
    assert res_crit["critical_count"] >= 1
