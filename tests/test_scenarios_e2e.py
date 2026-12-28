"""
End-to-End Scenario Verification Test Suite.
Tests all 8 operational flight scenarios under closed-loop simulation:
1. Normal Flight
2. Low Battery & RTH
3. GPS Failure & Fallback
4. Altitude Anomaly (Sink Rate)
5. Dynamic Obstacle Avoidance & Rerouting
6. High Wind Shear
7. Communication Loss Failsafe
8. Multiple Simultaneous Compound Failures
"""

import pytest
import time
from backend.simulation.drone_simulator import DroneSimulator
from backend.simulation.drone_state import FlightMode, GPSStatus, FailureType
from backend.navigation.route_manager import RouteManager
from backend.missions.mission_manager import MissionManager
from backend.scenarios.scenario_manager import ScenarioManager, ScenarioType
from backend.ai.anomaly_evaluator import HybridAnomalyEvaluator
from backend.copilot.copilot_engine import AICopilotEngine
from backend.telemetry.telemetry_processor import TelemetryProcessor


class SimulationHarness:
    def __init__(self):
        self.simulator = DroneSimulator(50.0, 50.0, 0.0)
        self.route_mgr = RouteManager(1000.0, 1000.0)
        self.mission_mgr = MissionManager()
        self.scenario_mgr = ScenarioManager(self.simulator, self.route_mgr, self.mission_mgr)
        self.tele_proc = TelemetryProcessor()
        self.evaluator = HybridAnomalyEvaluator()
        self.copilot = AICopilotEngine(autonomous_intervention=True)

    def step(self, seconds: float = 1.0, dt: float = 0.1):
        steps = int(seconds / dt)
        last_packet = None
        for _ in range(steps):
            self.simulator.step(dt)
            self.route_mgr.update(self.simulator.state, dt)
            nav_summary = self.route_mgr.get_navigation_summary()
            anomaly_report = self.evaluator.evaluate(self.simulator.state.to_dict())

            latest_p = self.tele_proc.history[-1] if self.tele_proc.history else None
            derived = latest_p.derived_metrics if latest_p else {}

            copilot_summary = self.copilot.evaluate(
                self.simulator.state,
                nav_summary,
                anomaly_report,
                self.route_mgr,
                derived,
            )

            last_packet = self.tele_proc.process_and_store(
                self.simulator.state,
                nav_summary,
                copilot_summary,
                anomaly_report,
            )
        return last_packet


def test_scenario_1_normal_flight():
    harness = SimulationHarness()
    harness.scenario_mgr.load_scenario(ScenarioType.NORMAL_FLIGHT)

    # Step for 5 seconds
    packet = harness.step(5.0)

    assert packet.drone["flight_mode"] in ("TAKEOFF", "WAYPOINT_NAV")
    assert packet.drone["z"] > 5.0
    assert packet.anomaly["severity"] == "NORMAL"
    assert packet.copilot["assessment"] == "NOMINAL_FLIGHT"


def test_scenario_2_low_battery_rth():
    harness = SimulationHarness()
    harness.scenario_mgr.load_scenario(ScenarioType.LOW_BATTERY)

    # Step simulation
    packet = harness.step(4.0)

    # Copilot must identify battery deficit and transition drone to RTH
    assert packet.anomaly["severity"] in ("WARNING", "CRITICAL")
    assert packet.copilot["assessment"] == "BATTERY_DEFICIT"
    assert harness.simulator.state.flight_mode == FlightMode.RTH
    # Destination must be home coordinates (50, 50)
    assert harness.simulator.state.target_x == 50.0
    assert harness.simulator.state.target_y == 50.0


def test_scenario_3_gps_failure_fallback():
    harness = SimulationHarness()
    harness.scenario_mgr.load_scenario(ScenarioType.GPS_FAILURE)

    packet = harness.step(3.0)

    assert packet.drone["gps_status"] == "NO_FIX"
    assert packet.anomaly["severity"] == "CRITICAL"
    assert packet.copilot["assessment"] == "GPS_DENIED_ENVIRONMENT"
    # Drone must hold position in dead reckoning
    assert harness.simulator.state.flight_mode == FlightMode.HOLD


def test_scenario_4_altitude_anomaly():
    harness = SimulationHarness()
    harness.scenario_mgr.load_scenario(ScenarioType.ALTITUDE_ANOMALY)

    packet = harness.step(3.0)

    assert packet.anomaly["severity"] == "CRITICAL"
    assert packet.copilot["assessment"] == "CRITICAL_ALTITUDE_LOSS"
    # Verify emergency recovery recommendation exists
    recs = packet.copilot["active_recommendations"]
    assert any(r["action_type"] == "EMERGENCY_THROTTLE_RECOVERY" for r in recs)


def test_scenario_5_dynamic_obstacle_avoidance():
    harness = SimulationHarness()
    harness.scenario_mgr.load_scenario(ScenarioType.OBSTACLE_DETECTION)

    # Let drone fly forward towards waypoint
    packet = harness.step(12.0)

    # The dynamic obstacle placed at (120, 85) must have triggered an autonomous reroute
    assert harness.route_mgr.reroute_history is not None
    assert len(harness.route_mgr.reroute_history) >= 1
    reroute = harness.route_mgr.reroute_history[0]
    assert reroute["event"] == "OBSTACLE_REROUTE"
    assert reroute["obstacle_x"] == 120.0

    # Ensure active route bypassed obstacle
    active_route = harness.route_mgr.active_route
    assert len(active_route) >= 2


def test_scenario_6_high_wind():
    harness = SimulationHarness()
    harness.scenario_mgr.load_scenario(ScenarioType.HIGH_WIND)

    packet = harness.step(3.0)

    assert packet.drone["wind_speed_ms"] >= 16.0
    assert packet.anomaly["severity"] in ("WARNING", "CRITICAL")
    recs = packet.copilot["active_recommendations"]
    assert any(r["action_type"] == "WIND_DRIFT_COMPENSATION" for r in recs)


def test_scenario_7_communication_loss():
    harness = SimulationHarness()
    harness.scenario_mgr.load_scenario(ScenarioType.COMMUNICATION_LOSS)

    packet = harness.step(3.0)

    assert packet.drone["comm_connected"] is False
    assert packet.copilot["assessment"] == "COMMS_LOST_FAILSAFE"
    assert harness.simulator.state.flight_mode == FlightMode.RTH


def test_scenario_8_multiple_simultaneous_failures():
    harness = SimulationHarness()
    harness.scenario_mgr.load_scenario(ScenarioType.MULTIPLE_SIMULTANEOUS_FAILURES)

    packet = harness.step(4.0)

    # Must detect compound conditions
    assert packet.anomaly["severity"] in ("WARNING", "CRITICAL")
    assert len(packet.drone["active_failures"]) >= 2
    # Safe RTH prioritized
    assert harness.simulator.state.flight_mode == FlightMode.RTH
