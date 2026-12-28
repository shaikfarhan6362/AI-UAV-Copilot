"""
Telemetry Processor & Time-Series History Buffer.
Validates raw flight states, calculates derived aerodynamics/power metrics,
and maintains a ring buffer for real-time charting.
"""

from typing import Dict, Any, List, Optional, Deque
from collections import deque
import math
import time
from config.simulation_config import SIM_CONFIG, BATTERY_CONFIG, DRONE_CONFIG
from backend.simulation.drone_state import DroneState
from backend.telemetry.telemetry_packet import TelemetryPacket


class TelemetryProcessor:
    def __init__(self, max_history_size: int = SIM_CONFIG.telemetry_history_max_len):
        self.max_history_size = max_history_size
        self.history: Deque[TelemetryPacket] = deque(maxlen=max_history_size)
        self.sequence_counter: int = 0
        self.last_battery_pct: float = 100.0
        self.last_timestamp: float = time.time()
        self.drain_rate_pct_min: float = 0.0

    def process_and_store(
        self,
        drone_state: DroneState,
        navigation_summary: Dict[str, Any],
        copilot_summary: Dict[str, Any],
        anomaly_summary: Dict[str, Any],
    ) -> TelemetryPacket:
        """
        Validates raw telemetry, computes rolling flight performance metrics,
        and pushes packet to the rolling history buffer.
        """
        self.sequence_counter += 1
        now = time.time()
        dt = max(0.01, now - self.last_timestamp)

        # 1. Validation & Sanity Bounds
        raw_drone = drone_state.to_dict()
        is_valid = self._validate_telemetry(raw_drone)

        # 2. Derived performance metrics
        # Battery drain rate (% / minute) with exponential smoothing
        instant_drain_rate = max(0.0, (self.last_battery_pct - drone_state.battery_percentage) / (dt / 60.0))
        self.drain_rate_pct_min = 0.85 * self.drain_rate_pct_min + 0.15 * instant_drain_rate
        self.last_battery_pct = drone_state.battery_percentage
        self.last_timestamp = now

        # Energy required to Return-To-Home calculation:
        # Distance to home / cruise speed gives time_to_home_s
        time_to_rth_s = drone_state.distance_to_home / max(1.0, DRONE_CONFIG.cruise_speed_ms)
        # Add climb time if lower than RTH altitude
        climb_delta = max(0.0, 40.0 - drone_state.z)
        time_to_rth_s += (climb_delta / DRONE_CONFIG.max_climb_speed_ms)
        # Power needed for RTH (at hover/cruise power ~260W)
        energy_needed_mah = (BATTERY_CONFIG.hover_power_w / max(10.0, drone_state.battery_voltage)) * (time_to_rth_s / 3600.0) * 1000.0
        pct_needed_to_rth = (energy_needed_mah / BATTERY_CONFIG.capacity_mah) * 100.0
        # RTH reserve margin: remaining % minus needed %
        rth_reserve_margin_pct = drone_state.battery_percentage - pct_needed_to_rth

        # Estimated max range remaining (km)
        if self.drain_rate_pct_min > 0.05 and drone_state.horizontal_speed > 1.0:
            remaining_mins = drone_state.battery_percentage / self.drain_rate_pct_min
            est_range_km = (remaining_mins * 60.0 * drone_state.horizontal_speed) / 1000.0
        else:
            est_range_km = 0.0

        derived = {
            "is_valid": is_valid,
            "drain_rate_pct_min": round(self.drain_rate_pct_min, 2),
            "time_to_rth_s": round(time_to_rth_s, 1),
            "pct_needed_to_rth": round(pct_needed_to_rth, 1),
            "rth_reserve_margin_pct": round(rth_reserve_margin_pct, 1),
            "estimated_range_km": round(est_range_km, 2),
            "energy_efficiency_wh_km": round(
                (drone_state.power_consumption_w / max(1.0, drone_state.horizontal_speed * 3.6)), 1
            ) if drone_state.horizontal_speed > 1.0 else 0.0,
        }

        packet = TelemetryPacket(
            sequence_id=self.sequence_counter,
            timestamp=now,
            drone=raw_drone,
            navigation=navigation_summary,
            copilot=copilot_summary,
            anomaly=anomaly_summary,
            derived_metrics=derived,
        )

        self.history.append(packet)
        return packet

    def _validate_telemetry(self, drone: Dict[str, Any]) -> bool:
        """Confirms that telemetry values are physically bounded and non-NaN."""
        if not (0.0 <= drone["battery_percentage"] <= 100.0):
            return False
        if not (11.0 <= drone["battery_voltage"] <= 17.5):
            return False
        if drone["z"] < 0.0 or drone["z"] > 500.0:
            return False
        if math.isnan(drone["x"]) or math.isnan(drone["y"]) or math.isnan(drone["z"]):
            return False
        return True

    def get_recent_history(self, count: int = 100) -> List[Dict[str, Any]]:
        """Returns the most recent N packets as dictionaries."""
        items = list(self.history)[-count:]
        return [p.to_dict() for p in items]

    def get_time_series_metric(self, metric_path: str, count: int = 100) -> List[Dict[str, Any]]:
        """
        Extracts specific time series for charting (e.g. 'drone.battery_percentage', 'drone.z').
        Returns list of {'timestamp': t, 'value': v}.
        """
        items = list(self.history)[-count:]
        result = []
        keys = metric_path.split(".")

        for p in items:
            p_dict = p.to_dict()
            val: Any = p_dict
            try:
                for k in keys:
                    val = val[k]
                result.append({"timestamp": round(p.timestamp, 1), "value": val})
            except (KeyError, TypeError):
                continue
        return result

    def clear(self) -> None:
        self.history.clear()
        self.sequence_counter = 0
        self.drain_rate_pct_min = 0.0
