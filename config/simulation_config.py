"""
Simulation and UAV System Configuration.
Defines drone physical characteristics, limits, environmental settings,
and deterministic safety thresholds.
"""

from dataclasses import dataclass, field
from typing import Dict, Any


@dataclass(frozen=True)
class DronePhysicsConfig:
    mass_kg: float = 1.8
    max_horizontal_speed_ms: float = 15.0
    max_climb_speed_ms: float = 4.0
    max_descent_speed_ms: float = 3.0
    max_horizontal_accel_ms2: float = 3.5
    max_vertical_accel_ms2: float = 2.5
    max_turn_rate_degs: float = 60.0
    drag_coefficient: float = 0.35
    cruise_speed_ms: float = 8.0
    default_cruise_altitude_m: float = 35.0


@dataclass(frozen=True)
class BatteryConfig:
    capacity_mah: float = 5000.0
    cells: int = 4
    nominal_voltage: float = 14.8
    fully_charged_voltage: float = 16.8
    cutoff_voltage: float = 13.0
    base_idle_power_w: float = 25.0
    hover_power_w: float = 240.0
    max_thrust_power_w: float = 520.0
    low_battery_warning_pct: float = 25.0
    critical_battery_pct: float = 12.0
    emergency_rth_buffer_pct: float = 10.0


@dataclass(frozen=True)
class NavigationConfig:
    world_width_m: float = 1000.0
    world_height_m: float = 1000.0
    grid_resolution_m: float = 5.0
    obstacle_safety_margin_m: float = 15.0
    sensor_detection_radius_m: float = 85.0
    sensor_fov_deg: float = 120.0
    waypoint_arrival_radius_m: float = 4.0
    rth_safe_altitude_m: float = 40.0
    max_path_smoothing_lookahead: int = 15


@dataclass(frozen=True)
class SafetyLimits:
    min_safe_altitude_m: float = 3.0
    max_safe_altitude_m: float = 120.0
    max_safe_horizontal_speed_ms: float = 16.5
    max_safe_descent_rate_ms: float = 3.5
    max_safe_wind_speed_ms: float = 14.0
    critical_wind_speed_ms: float = 18.0
    min_gps_satellites: int = 5
    max_gps_hdop: float = 3.0
    min_comms_rssi_dbm: float = 20.0


@dataclass(frozen=True)
class SimulationEngineConfig:
    tick_rate_hz: int = 10
    dt_seconds: float = 0.1
    telemetry_history_max_len: int = 1200
    websocket_broadcast_hz: int = 10
    default_home_x: float = 50.0
    default_home_y: float = 50.0
    default_home_z: float = 0.0


# Default global configuration instances
DRONE_CONFIG = DronePhysicsConfig()
BATTERY_CONFIG = BatteryConfig()
NAV_CONFIG = NavigationConfig()
SAFETY_LIMITS = SafetyLimits()
SIM_CONFIG = SimulationEngineConfig()
