"""
AI Copilot Decision Engine.
The primary intelligence core: synthesizes telemetry, anomaly diagnostics,
navigation geometry, and mission parameters to generate explainable,
actionable aeronautical recommendations and autonomous safety responses.
"""

from typing import Dict, Any, List, Optional
import time
from backend.simulation.drone_state import DroneState, FlightMode, GPSStatus, FailureType
from backend.navigation.route_manager import RouteManager
from backend.safety.safety_engine import Severity


class RecommendationUrgency:
    INFO = "INFO"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class CopilotDecision:
    def __init__(
        self,
        decision_id: str,
        action_type: str,
        urgency: str,
        title: str,
        explanation: str,
        recommended_action: str,
        auto_executable: bool = True,
    ):
        self.decision_id = decision_id
        self.action_type = action_type
        self.urgency = urgency
        self.title = title
        self.explanation = explanation
        self.recommended_action = recommended_action
        self.auto_executable = auto_executable
        self.timestamp = time.time()
        self.executed = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "decision_id": self.decision_id,
            "action_type": self.action_type,
            "urgency": self.urgency,
            "title": self.title,
            "explanation": self.explanation,
            "recommended_action": self.recommended_action,
            "auto_executable": self.auto_executable,
            "executed": self.executed,
            "timestamp": round(self.timestamp, 1),
        }


class AICopilotEngine:
    def __init__(self, autonomous_intervention: bool = True):
        self.autonomous_intervention = autonomous_intervention
        self.decision_log: List[CopilotDecision] = []
        self.active_recommendations: List[CopilotDecision] = []
        self.current_assessment: str = "NOMINAL"
        self.last_decision_time: float = 0.0

    def evaluate(
        self,
        drone_state: DroneState,
        navigation_summary: Dict[str, Any],
        anomaly_report: Dict[str, Any],
        route_manager: RouteManager,
        derived_metrics: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Synthesizes operational state and generates contextual recommendations.
        """
        self.active_recommendations.clear()
        recs: List[CopilotDecision] = []

        drone_dict = drone_state.to_dict()
        severity = anomaly_report.get("severity", "NORMAL")

        # 1. MISSION COMPLETE CHECK
        if navigation_summary.get("is_mission_complete", False):
            self.current_assessment = "MISSION_ACCOMPLISHED"
            dec = CopilotDecision(
                decision_id=f"dec-complete-{int(time.time())}",
                action_type="MISSION_COMPLETE",
                urgency=RecommendationUrgency.INFO,
                title="Mission Objectives Complete",
                explanation=f"UAV has successfully traversed all planned waypoints and reached destination coordinates ({drone_state.x:.0f}, {drone_state.y:.0f}). Flight time: {drone_state.total_flight_time_s:.0f}s.",
                recommended_action="Hold hover or initiate final descent and landing sequence.",
                auto_executable=False,
            )
            recs.append(dec)

        # 2. SEVERE DESCENT / ALTITUDE ANOMALY INTERVENTION
        uncontrolled_descent = any(
            a["condition"] == "UNCONTROLLED_DESCENT_RATE" for a in anomaly_report.get("alerts", [])
        )
        if uncontrolled_descent:
            self.current_assessment = "CRITICAL_ALTITUDE_LOSS"
            dec = CopilotDecision(
                decision_id=f"dec-descent-{int(time.time())}",
                action_type="EMERGENCY_THROTTLE_RECOVERY",
                urgency=RecommendationUrgency.CRITICAL,
                title="Uncommanded Sink Rate Intervention",
                explanation=f"UAV is descending at {abs(drone_state.vz):.2f} m/s while at {drone_state.z:.1f}m AGL. Thrust deficit detected. Structural impact predicted in {max(1.0, drone_state.z / max(0.1, abs(drone_state.vz))):.1f}s.",
                recommended_action="Command maximum vertical thrust to arrest plunge and stabilize altitude.",
                auto_executable=True,
            )
            recs.append(dec)
            if self.autonomous_intervention and drone_state.flight_mode != FlightMode.HOLD:
                drone_state.target_z = max(drone_state.z + 15.0, 35.0)
                dec.executed = True

        # 3. DYNAMIC OBSTACLE COLLISION & REROUTE
        latest_reroute = navigation_summary.get("latest_reroute")
        if latest_reroute and (time.time() - latest_reroute.get("timestamp", 0) < 5.0):
            dec = CopilotDecision(
                decision_id=f"dec-reroute-{int(time.time())}",
                action_type="OBSTACLE_AVOIDANCE_PATH",
                urgency=RecommendationUrgency.HIGH,
                title="Dynamic Obstacle Avoidance Engaged",
                explanation=f"Airspace obstacle {latest_reroute.get('obstacle_id')} detected on active trajectory at ({latest_reroute.get('obstacle_x'):.0f}, {latest_reroute.get('obstacle_y'):.0f}). Autonomous A* engine has replanned a safe alternative path maintaining a 15m clearance envelope.",
                recommended_action="Continue following recalculated collision-free route to destination.",
                auto_executable=True,
            )
            dec.executed = True
            recs.append(dec)

        # 4. LOW BATTERY & INSUFFICIENT RTH MARGIN
        rth_reserve_margin = derived_metrics.get("rth_reserve_margin_pct", 100.0)
        pct_needed_rth = derived_metrics.get("pct_needed_to_rth", 0.0)
        is_low_battery_alert = any(
            a["condition"] in ("LOW_BATTERY_WARNING", "CRITICAL_BATTERY_EXHAUSTION")
            for a in anomaly_report.get("alerts", [])
        )

        if (rth_reserve_margin < 12.0 or is_low_battery_alert) and drone_state.flight_mode not in (
            FlightMode.RTH,
            FlightMode.LANDING,
            FlightMode.IDLE,
        ):
            self.current_assessment = "BATTERY_DEFICIT"
            urg = RecommendationUrgency.CRITICAL if rth_reserve_margin < 5.0 else RecommendationUrgency.HIGH
            dec = CopilotDecision(
                decision_id=f"dec-rth-bat-{int(time.time())}",
                action_type="RETURN_TO_HOME",
                urgency=urg,
                title="Energy Reserve Deficit: RTH Required",
                explanation=f"Current battery level ({drone_state.battery_percentage:.1f}%) cannot sustain ongoing mission flight. RTH requires {pct_needed_rth:.1f}% energy for a {drone_state.distance_to_home:.0f}m flight back to base. Net reserve margin ({rth_reserve_margin:.1f}%) has breached minimum safe threshold (12.0%).",
                recommended_action="Abort mission immediately and command autonomous Return-To-Home.",
                auto_executable=True,
            )
            recs.append(dec)
            if self.autonomous_intervention:
                route_manager.initiate_return_to_home(drone_state)
                dec.executed = True

        # 5. GPS FAILURE & INERTIAL FALLBACK
        gps_lost = drone_state.gps_status == GPSStatus.NO_FIX or any(
            a["condition"] == "GPS_LOCK_LOST" for a in anomaly_report.get("alerts", [])
        )
        if gps_lost:
            self.current_assessment = "GPS_DENIED_ENVIRONMENT"
            dec = CopilotDecision(
                decision_id=f"dec-gps-{int(time.time())}",
                action_type="FALLBACK_INERTIAL_HOLD",
                urgency=RecommendationUrgency.CRITICAL,
                title="GPS Failure: Inertial Dead-Reckoning Active",
                explanation="Complete satellite lock loss (0 satellites, HDOP invalid). Waypoint navigation accuracy cannot be certified due to cumulative dead-reckoning drift.",
                recommended_action="Transition flight mode to Position Hold / Optical Flow hover, disengage automated long-range routes, and prepare for manual descent.",
                auto_executable=True,
            )
            recs.append(dec)
            if self.autonomous_intervention and drone_state.flight_mode in (FlightMode.WAYPOINT_NAV, FlightMode.TAKEOFF):
                drone_state.flight_mode = FlightMode.HOLD
                dec.executed = True

        # 6. HIGH WIND DISTURBANCE & CRAB ANGLE
        high_wind = drone_state.wind_speed_ms >= 14.0 or any(
            a["condition"] in ("HIGH_CROSSWIND_WARNING", "SEVERE_WIND_SHEAR")
            for a in anomaly_report.get("alerts", [])
        )
        if high_wind:
            if self.current_assessment == "NOMINAL":
                self.current_assessment = "ADVERSE_WEATHER"
            dec = CopilotDecision(
                decision_id=f"dec-wind-{int(time.time())}",
                action_type="WIND_DRIFT_COMPENSATION",
                urgency=RecommendationUrgency.MEDIUM,
                title="High Crosswind Compensation",
                explanation=f"Ambient wind speed of {drone_state.wind_speed_ms:.1f} m/s from {drone_state.wind_direction_deg:.0f}° causing lateral aerodynamic drift. Power draw increased to counter wind resistance.",
                recommended_action="Apply crab heading offset into the wind vector and reduce target cruise speed from 8.0 m/s to 5.5 m/s to preserve battery.",
                auto_executable=True,
            )
            recs.append(dec)

        # 7. COMMUNICATION LOSS FAILSAFE
        comm_lost = not drone_state.comm_connected or any(
            a["condition"] == "COMMUNICATION_LINK_LOST" for a in anomaly_report.get("alerts", [])
        )
        if comm_lost:
            self.current_assessment = "COMMS_LOST_FAILSAFE"
            dec = CopilotDecision(
                decision_id=f"dec-comm-{int(time.time())}",
                action_type="COMM_LOSS_RTH_FAILSAFE",
                urgency=RecommendationUrgency.CRITICAL,
                title="Telemetry Link Down: Autonomous Failsafe",
                explanation="UAV has lost ground station command link. Autonomous failsafe logic engaged.",
                recommended_action="Execute autonomous Return-To-Home trajectory without waiting for manual command.",
                auto_executable=True,
            )
            recs.append(dec)
            if self.autonomous_intervention and drone_state.flight_mode not in (FlightMode.RTH, FlightMode.LANDING):
                route_manager.initiate_return_to_home(drone_state)
                dec.executed = True

        # Nominal flight state
        if not recs and severity == "NORMAL":
            self.current_assessment = "NOMINAL_FLIGHT"

        # Log unique decisions
        for r in recs:
            if not any(d.action_type == r.action_type and (time.time() - d.timestamp < 10.0) for d in self.decision_log):
                self.decision_log.append(r)
                if len(self.decision_log) > 50:
                    self.decision_log.pop(0)

        self.active_recommendations = recs

        return {
            "assessment": self.current_assessment,
            "autonomous_intervention_active": self.autonomous_intervention,
            "active_recommendations": [r.to_dict() for r in self.active_recommendations],
            "decision_history": [d.to_dict() for d in self.decision_log[-15:]],
            "recommendation_count": len(self.active_recommendations),
        }
