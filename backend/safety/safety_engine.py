"""
Deterministic Rule-Based Safety Engine.
Evaluates strict aeronautical safety boundaries and generates actionable diagnostic alerts.
"""

from typing import Dict, Any, List, Optional
from enum import Enum
from config.simulation_config import SAFETY_LIMITS, BATTERY_CONFIG, DRONE_CONFIG


class Severity(str, Enum):
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class SafetyAlert:
    def __init__(
        self,
        condition: str,
        severity: Severity,
        telemetry_snapshot: Dict[str, Any],
        explanation: str,
        recommended_response: str,
    ):
        self.condition = condition
        self.severity = severity
        self.telemetry_snapshot = telemetry_snapshot
        self.explanation = explanation
        self.recommended_response = recommended_response

    def to_dict(self) -> Dict[str, Any]:
        return {
            "condition": self.condition,
            "severity": self.severity.value,
            "telemetry_snapshot": self.telemetry_snapshot,
            "explanation": self.explanation,
            "recommended_response": self.recommended_response,
        }


class SafetyRuleEngine:
    def __init__(self):
        self.limits = SAFETY_LIMITS
        self.battery_limits = BATTERY_CONFIG
        self.drone_limits = DRONE_CONFIG

    def evaluate(self, drone: Dict[str, Any]) -> List[SafetyAlert]:
        """
        Evaluates active telemetry against deterministic flight safety rules.
        Returns a list of SafetyAlert instances.
        """
        alerts: List[SafetyAlert] = []

        bat_pct = drone.get("battery_percentage", 100.0)
        bat_volts = drone.get("battery_voltage", 16.0)
        z = drone.get("z", 0.0)
        vz = drone.get("vz", 0.0)
        h_speed = drone.get("horizontal_speed", 0.0)
        flight_mode = drone.get("flight_mode", "IDLE")
        gps_status = drone.get("gps_status", "FIX_3D")
        gps_sats = drone.get("gps_satellites", 12)
        gps_hdop = drone.get("gps_hdop", 1.0)
        comm_connected = drone.get("comm_connected", True)
        comm_rssi = drone.get("comm_rssi_dbm", -50.0)
        wind_speed = drone.get("wind_speed_ms", 0.0)

        # 1. BATTERY RULES
        if bat_pct <= self.battery_limits.critical_battery_pct or bat_volts <= self.battery_limits.cutoff_voltage + 0.3:
            alerts.append(
                SafetyAlert(
                    condition="CRITICAL_BATTERY_EXHAUSTION",
                    severity=Severity.CRITICAL,
                    telemetry_snapshot={"battery_pct": bat_pct, "battery_volts": bat_volts},
                    explanation=f"Battery critically low at {bat_pct:.1f}% ({bat_volts:.2f}V). Imminent loss of power.",
                    recommended_response="Execute immediate emergency descent or land at current coordinates to prevent crash.",
                )
            )
        elif bat_pct <= self.battery_limits.low_battery_warning_pct or bat_volts <= 14.2:
            alerts.append(
                SafetyAlert(
                    condition="LOW_BATTERY_WARNING",
                    severity=Severity.WARNING,
                    telemetry_snapshot={"battery_pct": bat_pct, "battery_volts": bat_volts},
                    explanation=f"Battery level ({bat_pct:.1f}%) has fallen below the 25% safety reserve threshold.",
                    recommended_response="Abort mission and initiate Return-To-Home (RTH) immediately while sufficient reserve remains.",
                )
            )

        # 2. ALTITUDE & DESCENT RULES
        if flight_mode not in ("IDLE", "LANDING") and z > 5.0 and vz < -self.limits.max_safe_descent_rate_ms:
            alerts.append(
                SafetyAlert(
                    condition="UNCONTROLLED_DESCENT_RATE",
                    severity=Severity.CRITICAL,
                    telemetry_snapshot={"vz": vz, "altitude_z": z},
                    explanation=f"Abnormal sink rate of {abs(vz):.2f} m/s detected (safe limit: {self.limits.max_safe_descent_rate_ms} m/s). Motor thrust deficit.",
                    recommended_response="Command maximum recovery throttle to arrest descent. If descent persists, prepare emergency landing sequence.",
                )
            )
        elif flight_mode not in ("IDLE", "LANDING") and z > 5.0 and vz < -2.4:
            alerts.append(
                SafetyAlert(
                    condition="HIGH_DESCENT_RATE_WARNING",
                    severity=Severity.WARNING,
                    telemetry_snapshot={"vz": vz, "altitude_z": z},
                    explanation=f"High rate of descent ({abs(vz):.2f} m/s) approaching warning boundaries.",
                    recommended_response="Modulate vertical climb throttle to stabilize altitude.",
                )
            )

        if z > self.limits.max_safe_altitude_m:
            alerts.append(
                SafetyAlert(
                    condition="AIRSPACE_CEILING_BREACH",
                    severity=Severity.WARNING,
                    telemetry_snapshot={"altitude_z": z, "ceiling_m": self.limits.max_safe_altitude_m},
                    explanation=f"UAV altitude ({z:.1f}m) exceeds regulatory ceiling ({self.limits.max_safe_altitude_m}m).",
                    recommended_response="Descend immediately to maintain flight within legal operational envelope.",
                )
            )

        # 3. GPS INTEGRITY RULES
        if gps_status == "NO_FIX" or gps_sats == 0 or gps_hdop > 10.0:
            alerts.append(
                SafetyAlert(
                    condition="GPS_LOCK_LOST",
                    severity=Severity.CRITICAL,
                    telemetry_snapshot={"gps_status": gps_status, "satellites": gps_sats, "hdop": gps_hdop},
                    explanation="Total loss of GPS satellite navigation fix. Position confidence zero.",
                    recommended_response="Switch to dead-reckoning / optical-flow inertial hold mode. Hold hover or descend to ground.",
                )
            )
        elif gps_sats < self.limits.min_gps_satellites or gps_hdop > self.limits.max_gps_hdop:
            alerts.append(
                SafetyAlert(
                    condition="GPS_INTEGRITY_DEGRADED",
                    severity=Severity.WARNING,
                    telemetry_snapshot={"satellites": gps_sats, "hdop": gps_hdop},
                    explanation=f"GPS geometry degraded (HDOP: {gps_hdop:.2f}, Sats: {gps_sats}). Possible multi-path interference.",
                    recommended_response="Increase position hold margin and monitor drift.",
                )
            )

        # 4. COMMUNICATION LINK RULES
        if not comm_connected or comm_rssi < -100.0:
            alerts.append(
                SafetyAlert(
                    condition="COMMUNICATION_LINK_LOST",
                    severity=Severity.CRITICAL,
                    telemetry_snapshot={"comm_connected": comm_connected, "rssi_dbm": comm_rssi},
                    explanation="Ground control telemetry link lost (signal below receiver threshold).",
                    recommended_response="Engage autonomous failsafe: wait 10s for reconnect, then execute autonomous Return-To-Home.",
                )
            )
        elif comm_rssi < -85.0:
            alerts.append(
                SafetyAlert(
                    condition="COMMUNICATION_LINK_DEGRADED",
                    severity=Severity.WARNING,
                    telemetry_snapshot={"rssi_dbm": comm_rssi},
                    explanation=f"Weak telemetry signal ({comm_rssi:.1f} dBm). Risk of packet loss.",
                    recommended_response="Maintain line-of-sight and avoid long-range flight legs.",
                )
            )

        # 5. WIND & SPEED RULES
        if wind_speed >= self.limits.critical_wind_speed_ms:
            alerts.append(
                SafetyAlert(
                    condition="SEVERE_WIND_SHEAR",
                    severity=Severity.CRITICAL,
                    telemetry_snapshot={"wind_speed_ms": wind_speed},
                    explanation=f"Environmental wind speed ({wind_speed:.1f} m/s) exceeds maximum aerodynamic control threshold.",
                    recommended_response="Orient drone into wind vector, reduce speed, and land at nearest safe coordinates.",
                )
            )
        elif wind_speed >= self.limits.max_safe_wind_speed_ms:
            alerts.append(
                SafetyAlert(
                    condition="HIGH_CROSSWIND_WARNING",
                    severity=Severity.WARNING,
                    telemetry_snapshot={"wind_speed_ms": wind_speed},
                    explanation=f"Strong crosswind ({wind_speed:.1f} m/s) causing aerodynamic drift and higher power consumption.",
                    recommended_response="Apply crab angle compensation and reduce cruise speed.",
                )
            )

        if h_speed > self.limits.max_safe_horizontal_speed_ms:
            alerts.append(
                SafetyAlert(
                    condition="OVERSPEED_CONDITION",
                    severity=Severity.CRITICAL,
                    telemetry_snapshot={"speed_ms": h_speed, "limit_ms": self.limits.max_safe_horizontal_speed_ms},
                    explanation=f"Airspeed ({h_speed:.1f} m/s) exceeds structural airframe limit.",
                    recommended_response="Command immediate reverse thrust to decelerate.",
                )
            )

        return alerts
