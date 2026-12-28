"""
Unit tests for AI Copilot Decision Engine.
Verifies context-aware reasoning, explanation generation,
and autonomous safety intervention logic.
"""

import pytest
import time
from backend.simulation.drone_state import DroneState, FlightMode, GPSStatus
from backend.navigation.route_manager import RouteManager
from backend.copilot.copilot_engine import AICopilotEngine


def test_copilot_low_battery_rth_decision():
    copilot = AICopilotEngine(autonomous_intervention=True)
    route_mgr = RouteManager(world_width=1000.0, world_height=1000.0)
    drone_state = DroneState(
        x=500.0,
        y=500.0,
        z=35.0,
        home_x=50.0,
        home_y=50.0,
        battery_percentage=19.0,
        battery_voltage=14.0,
        flight_mode=FlightMode.WAYPOINT_NAV,
    )

    nav_summary = {"is_mission_complete": False}
    anomaly_report = {
        "severity": "WARNING",
        "alerts": [{"condition": "LOW_BATTERY_WARNING", "severity": "WARNING"}],
    }
    derived = {"rth_reserve_margin_pct": 3.0, "pct_needed_to_rth": 16.0}

    summary = copilot.evaluate(drone_state, nav_summary, anomaly_report, route_mgr, derived)

    assert summary["assessment"] == "BATTERY_DEFICIT"
    assert len(summary["active_recommendations"]) >= 1

    rth_rec = next(r for r in summary["active_recommendations"] if r["action_type"] == "RETURN_TO_HOME")
    assert "RTH" in rth_rec["title"]
    assert "reserve margin" in rth_rec["explanation"]
    assert rth_rec["executed"] is True
    # Verify drone state was shifted to RTH
    assert drone_state.flight_mode == FlightMode.RTH


def test_copilot_altitude_loss_intervention():
    copilot = AICopilotEngine(autonomous_intervention=True)
    route_mgr = RouteManager()
    drone_state = DroneState(
        x=200.0,
        y=200.0,
        z=25.0,
        vz=-4.5,  # Plunging downwards
        flight_mode=FlightMode.WAYPOINT_NAV,
    )

    nav_summary = {"is_mission_complete": False}
    anomaly_report = {
        "severity": "CRITICAL",
        "alerts": [{"condition": "UNCONTROLLED_DESCENT_RATE", "severity": "CRITICAL"}],
    }
    derived = {"rth_reserve_margin_pct": 50.0}

    summary = copilot.evaluate(drone_state, nav_summary, anomaly_report, route_mgr, derived)

    assert summary["assessment"] == "CRITICAL_ALTITUDE_LOSS"
    descent_rec = next(r for r in summary["active_recommendations"] if r["action_type"] == "EMERGENCY_THROTTLE_RECOVERY")
    assert descent_rec["urgency"] == "CRITICAL"
    assert "descending at" in descent_rec["explanation"]
    # Check that copilot commanded target_z to climb and recover
    assert drone_state.target_z > 25.0


def test_copilot_gps_failure_fallback():
    copilot = AICopilotEngine(autonomous_intervention=True)
    route_mgr = RouteManager()
    drone_state = DroneState(
        x=300.0,
        y=300.0,
        z=35.0,
        gps_status=GPSStatus.NO_FIX,
        gps_satellites=0,
        flight_mode=FlightMode.WAYPOINT_NAV,
    )

    nav_summary = {"is_mission_complete": False}
    anomaly_report = {
        "severity": "CRITICAL",
        "alerts": [{"condition": "GPS_LOCK_LOST", "severity": "CRITICAL"}],
    }
    derived = {"rth_reserve_margin_pct": 50.0}

    summary = copilot.evaluate(drone_state, nav_summary, anomaly_report, route_mgr, derived)

    assert summary["assessment"] == "GPS_DENIED_ENVIRONMENT"
    gps_rec = next(r for r in summary["active_recommendations"] if r["action_type"] == "FALLBACK_INERTIAL_HOLD")
    assert "Inertial Dead-Reckoning" in gps_rec["title"]
    assert drone_state.flight_mode == FlightMode.HOLD


def test_copilot_mission_complete():
    copilot = AICopilotEngine(autonomous_intervention=False)
    route_mgr = RouteManager()
    drone_state = DroneState(x=500.0, y=500.0, z=35.0, flight_mode=FlightMode.HOLD)

    nav_summary = {"is_mission_complete": True}
    anomaly_report = {"severity": "NORMAL", "alerts": []}
    derived = {"rth_reserve_margin_pct": 60.0}

    summary = copilot.evaluate(drone_state, nav_summary, anomaly_report, route_mgr, derived)

    assert summary["assessment"] == "MISSION_ACCOMPLISHED"
    complete_rec = next(r for r in summary["active_recommendations"] if r["action_type"] == "MISSION_COMPLETE")
    assert "Mission Objectives Complete" in complete_rec["title"]
