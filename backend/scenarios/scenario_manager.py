"""
Flight Scenario Simulation Manager.
Implements the 8 core operational and emergency test scenarios
with dynamic fault injection and dynamic obstacle placement.
"""

from typing import Dict, Any, List, Optional
from backend.simulation.drone_simulator import DroneSimulator
from backend.simulation.drone_state import FailureType, FlightMode
from backend.navigation.route_manager import RouteManager
from backend.missions.mission_manager import MissionManager


class ScenarioType:
    NORMAL_FLIGHT = "NORMAL_FLIGHT"
    LOW_BATTERY = "LOW_BATTERY"
    GPS_FAILURE = "GPS_FAILURE"
    ALTITUDE_ANOMALY = "ALTITUDE_ANOMALY"
    OBSTACLE_DETECTION = "OBSTACLE_DETECTION"
    HIGH_WIND = "HIGH_WIND"
    COMMUNICATION_LOSS = "COMMUNICATION_LOSS"
    MULTIPLE_SIMULTANEOUS_FAILURES = "MULTIPLE_SIMULTANEOUS_FAILURES"


class ScenarioManager:
    def __init__(
        self,
        simulator: DroneSimulator,
        route_manager: RouteManager,
        mission_manager: MissionManager,
    ):
        self.simulator = simulator
        self.route_manager = route_manager
        self.mission_manager = mission_manager
        self.active_scenario_name: str = ScenarioType.NORMAL_FLIGHT

    def get_available_scenarios(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": ScenarioType.NORMAL_FLIGHT,
                "name": "1. Normal Flight",
                "description": "Standard nominal waypoint transit with optimal GPS, nominal battery discharge, and light breeze.",
                "expected_behavior": "Drone follows optimal A* route without deviations or warnings.",
            },
            {
                "id": ScenarioType.LOW_BATTERY,
                "name": "2. Low Battery & RTH",
                "description": "Accelerated battery discharge mid-mission triggers reserve deficit.",
                "expected_behavior": "AI Copilot detects reserve deficit, issues explanation, and initiates autonomous Return-To-Home.",
            },
            {
                "id": ScenarioType.GPS_FAILURE,
                "name": "3. GPS Failure",
                "description": "Total loss of GPS satellite lock (0 satellites, invalid HDOP).",
                "expected_behavior": "AI Copilot halts route guidance, activates Inertial Hold dead-reckoning, and advises descent.",
            },
            {
                "id": ScenarioType.ALTITUDE_ANOMALY,
                "name": "4. Altitude Anomaly (Sink Rate)",
                "description": "Sudden motor power loss induces an uncommanded sink rate (-4.2 m/s).",
                "expected_behavior": "Critical alert triggered; AI Copilot commands emergency throttle recovery to arrest descent.",
            },
            {
                "id": ScenarioType.OBSTACLE_DETECTION,
                "name": "5. Dynamic Obstacle Avoidance",
                "description": "A dynamic obstacle appears directly across the drone's active route corridor.",
                "expected_behavior": "Drone radar senses obstruction at 80m; AI Copilot engages autonomous A* rerouting around obstacle.",
            },
            {
                "id": ScenarioType.HIGH_WIND,
                "name": "6. High Wind Shear",
                "description": "Severe 16.5 m/s crosswind hits drone airframe causing aerodynamic drift.",
                "expected_behavior": "AI Copilot calculates drift vector, applies crab angle heading offset, and moderates cruise speed.",
            },
            {
                "id": ScenarioType.COMMUNICATION_LOSS,
                "name": "7. Communication Loss",
                "description": "Ground station telemetry signal drops (-115 dBm, 100% packet loss).",
                "expected_behavior": "Autonomous comms-loss failsafe engages; drone returns home automatically without operator link.",
            },
            {
                "id": ScenarioType.MULTIPLE_SIMULTANEOUS_FAILURES,
                "name": "8. Compound Multi-Failure Stress Test",
                "description": "Simultaneous High Crosswind + Sudden Dynamic Obstacle + Low Battery.",
                "expected_behavior": "Copilot prioritizes safety hierarchy: avoids obstacle while executing Return-To-Home with wind compensation.",
            },
        ]

    def load_scenario(self, scenario_id: str) -> Dict[str, Any]:
        """Sets up and activates a specific flight scenario."""
        # 1. Reset simulator to clean baseline
        self.simulator.reset()
        self.simulator.clear_all_failures()
        self.route_manager.clear_dynamic_obstacles()

        # Arm and takeoff to 35m cruise altitude
        self.simulator.arm_and_takeoff(35.0)

        # For in-flight emergency scenarios, initialize airborne in cruise
        if scenario_id != ScenarioType.NORMAL_FLIGHT:
            self.simulator.state.z = 35.0
            self.simulator.state.flight_mode = FlightMode.WAYPOINT_NAV
            self.simulator.state.target_z = 35.0

        # Set standard test mission (from [50, 50] to [750, 750])
        self.route_manager.set_mission(
            start_pos=(50.0, 50.0),
            destination=(750.0, 750.0),
            intermediate_waypoints=[(350.0, 200.0), (550.0, 550.0)],
            altitude=35.0,
        )
        self.mission_manager.start_active_mission(initial_battery=100.0)

        self.active_scenario_name = scenario_id

        # 2. Inject scenario-specific conditions
        if scenario_id == ScenarioType.NORMAL_FLIGHT:
            self.simulator.set_wind(speed_ms=2.5, direction_deg=45.0)

        elif scenario_id == ScenarioType.LOW_BATTERY:
            # Set battery to 24% to immediately provoke RTH evaluation
            self.simulator.state.battery_percentage = 24.0
            self.simulator.state.battery_consumed_mah = (1.0 - 0.24) * self.simulator.physics.battery_config.capacity_mah
            self.simulator.inject_failure(FailureType.LOW_BATTERY.value)

        elif scenario_id == ScenarioType.GPS_FAILURE:
            self.simulator.inject_failure(FailureType.GPS_FAILURE.value)

        elif scenario_id == ScenarioType.ALTITUDE_ANOMALY:
            # Let drone fly, then inject altitude sink rate
            self.simulator.inject_failure(FailureType.ALTITUDE_ANOMALY.value)

        elif scenario_id == ScenarioType.OBSTACLE_DETECTION:
            # Place a dynamic obstacle directly along the flight corridor (120, 85) within radar horizon
            self.route_manager.add_dynamic_obstacle(x=120.0, y=85.0, radius=25.0, safety_buffer=15.0)

        elif scenario_id == ScenarioType.HIGH_WIND:
            self.simulator.set_wind(speed_ms=16.5, direction_deg=90.0)
            self.simulator.inject_failure(FailureType.HIGH_WIND.value)

        elif scenario_id == ScenarioType.COMMUNICATION_LOSS:
            self.simulator.inject_failure(FailureType.COMM_LOSS.value)

        elif scenario_id == ScenarioType.MULTIPLE_SIMULTANEOUS_FAILURES:
            # Low battery + High wind + Dynamic obstacle
            self.simulator.state.battery_percentage = 22.0
            self.simulator.state.battery_consumed_mah = (1.0 - 0.22) * self.simulator.physics.battery_config.capacity_mah
            self.simulator.inject_failure(FailureType.LOW_BATTERY.value)
            self.simulator.set_wind(speed_ms=15.0, direction_deg=180.0)
            self.simulator.inject_failure(FailureType.HIGH_WIND.value)
            self.route_manager.add_dynamic_obstacle(x=200.0, y=125.0, radius=25.0, safety_buffer=15.0)

        return {
            "status": "LOADED",
            "scenario_id": scenario_id,
            "active_failures": list(self.simulator.state.active_failures),
            "wind_speed_ms": self.simulator.state.wind_speed_ms,
            "obstacle_count": len(self.route_manager.obstacles),
        }
