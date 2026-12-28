"""
Drone State Representation.
Maintains full operational and kinematic state of the UAV.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, List, Set, Optional
import time
import math


class FlightMode(str, Enum):
    IDLE = "IDLE"
    TAKEOFF = "TAKEOFF"
    WAYPOINT_NAV = "WAYPOINT_NAV"
    HOLD = "HOLD"
    AVOIDANCE = "AVOIDANCE"
    RTH = "RTH"
    LANDING = "LANDING"
    EMERGENCY_LAND = "EMERGENCY_LAND"
    EMERGENCY_STOP = "EMERGENCY_STOP"


class GPSStatus(str, Enum):
    FIX_3D = "FIX_3D"
    FIX_2D = "FIX_2D"
    NO_FIX = "NO_FIX"


class FailureType(str, Enum):
    LOW_BATTERY = "LOW_BATTERY"
    GPS_FAILURE = "GPS_FAILURE"
    ALTITUDE_ANOMALY = "ALTITUDE_ANOMALY"
    HIGH_WIND = "HIGH_WIND"
    COMM_LOSS = "COMM_LOSS"
    MOTOR_DEGRADATION = "MOTOR_DEGRADATION"


@dataclass
class DroneState:
    # Coordinates in simulated metric space (origin [0, 0, 0])
    x: float = 50.0
    y: float = 50.0
    z: float = 0.0  # Altitude above ground level (m)

    # GPS Projected Coordinates (Reference origin lat=37.7749, lon=-122.4194)
    latitude: float = 37.7749
    longitude: float = -122.4194

    # Velocities (m/s)
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0  # Positive is climbing, negative is descending

    # Accelerations (m/s^2)
    ax: float = 0.0
    ay: float = 0.0
    az: float = 0.0

    # Attitude / Orientation (degrees)
    heading_deg: float = 0.0  # 0 = North (+Y), 90 = East (+X)
    pitch_deg: float = 0.0
    roll_deg: float = 0.0

    # Battery Subsystem
    battery_percentage: float = 100.0
    battery_voltage: float = 16.8
    battery_current_a: float = 0.0
    battery_consumed_mah: float = 0.0
    power_consumption_w: float = 0.0
    estimated_flight_time_remaining_s: float = 1500.0

    # GPS Subsystem
    gps_status: GPSStatus = GPSStatus.FIX_3D
    gps_satellites: int = 12
    gps_hdop: float = 0.9
    gps_signal_strength_pct: float = 98.0

    # Communications Subsystem
    comm_rssi_dbm: float = -42.0
    comm_connected: bool = True
    comm_packet_loss_pct: float = 0.1

    # Navigation & Mission State
    flight_mode: FlightMode = FlightMode.IDLE
    current_mission_id: Optional[str] = None
    current_waypoint_index: int = 0
    total_waypoints: int = 0
    home_x: float = 50.0
    home_y: float = 50.0
    home_z: float = 0.0
    target_x: float = 50.0
    target_y: float = 50.0
    target_z: float = 0.0

    # Environment
    wind_speed_ms: float = 2.0
    wind_direction_deg: float = 45.0
    ambient_temp_c: float = 22.0

    # Active Injected Failures
    active_failures: Set[str] = field(default_factory=set)

    # Mission History Metrics
    total_flight_time_s: float = 0.0
    total_distance_traveled_m: float = 0.0
    timestamp: float = field(default_factory=time.time)

    @property
    def horizontal_speed(self) -> float:
        return math.sqrt(self.vx * self.vx + self.vy * self.vy)

    @property
    def total_speed(self) -> float:
        return math.sqrt(self.vx * self.vx + self.vy * self.vy + self.vz * self.vz)

    @property
    def distance_to_home(self) -> float:
        dx = self.x - self.home_x
        dy = self.y - self.home_y
        dz = self.z - self.home_z
        return math.sqrt(dx * dx + dy * dy + dz * dz)

    @property
    def distance_to_target(self) -> float:
        dx = self.x - self.target_x
        dy = self.y - self.target_y
        dz = self.z - self.target_z
        return math.sqrt(dx * dx + dy * dy + dz * dz)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "z": round(self.z, 2),
            "latitude": round(self.latitude, 6),
            "longitude": round(self.longitude, 6),
            "vx": round(self.vx, 2),
            "vy": round(self.vy, 2),
            "vz": round(self.vz, 2),
            "ax": round(self.ax, 2),
            "ay": round(self.ay, 2),
            "az": round(self.az, 2),
            "horizontal_speed": round(self.horizontal_speed, 2),
            "total_speed": round(self.total_speed, 2),
            "heading_deg": round(self.heading_deg, 1),
            "pitch_deg": round(self.pitch_deg, 1),
            "roll_deg": round(self.roll_deg, 1),
            "battery_percentage": round(self.battery_percentage, 1),
            "battery_voltage": round(self.battery_voltage, 2),
            "battery_current_a": round(self.battery_current_a, 1),
            "battery_consumed_mah": round(self.battery_consumed_mah, 1),
            "power_consumption_w": round(self.power_consumption_w, 1),
            "estimated_flight_time_remaining_s": round(self.estimated_flight_time_remaining_s, 0),
            "gps_status": self.gps_status.value,
            "gps_satellites": self.gps_satellites,
            "gps_hdop": round(self.gps_hdop, 2),
            "gps_signal_strength_pct": round(self.gps_signal_strength_pct, 1),
            "comm_rssi_dbm": round(self.comm_rssi_dbm, 1),
            "comm_connected": self.comm_connected,
            "comm_packet_loss_pct": round(self.comm_packet_loss_pct, 1),
            "flight_mode": self.flight_mode.value,
            "current_mission_id": self.current_mission_id,
            "current_waypoint_index": self.current_waypoint_index,
            "total_waypoints": self.total_waypoints,
            "home_x": round(self.home_x, 2),
            "home_y": round(self.home_y, 2),
            "home_z": round(self.home_z, 2),
            "target_x": round(self.target_x, 2),
            "target_y": round(self.target_y, 2),
            "target_z": round(self.target_z, 2),
            "distance_to_home": round(self.distance_to_home, 1),
            "distance_to_target": round(self.distance_to_target, 1),
            "wind_speed_ms": round(self.wind_speed_ms, 2),
            "wind_direction_deg": round(self.wind_direction_deg, 1),
            "active_failures": list(self.active_failures),
            "total_flight_time_s": round(self.total_flight_time_s, 1),
            "total_distance_traveled_m": round(self.total_distance_traveled_m, 1),
            "timestamp": self.timestamp,
        }
