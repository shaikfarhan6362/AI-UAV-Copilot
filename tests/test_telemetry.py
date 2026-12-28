"""
Unit tests for Telemetry Pipeline & Processor.
"""

import pytest
import time
from backend.simulation.drone_state import DroneState, FlightMode
from backend.telemetry.telemetry_processor import TelemetryProcessor


def test_telemetry_processing_and_validation():
    processor = TelemetryProcessor(max_history_size=50)
    state = DroneState(x=100.0, y=100.0, z=35.0, battery_percentage=95.0, battery_voltage=16.2)

    nav_summary = {"active_route": [], "current_wp_index": 0}
    copilot_summary = {"assessment": "NOMINAL"}
    anomaly_summary = {"status": "NORMAL"}

    packet = processor.process_and_store(state, nav_summary, copilot_summary, anomaly_summary)

    assert packet.sequence_id == 1
    assert packet.drone["x"] == 100.0
    assert packet.derived_metrics["is_valid"] is True
    assert "time_to_rth_s" in packet.derived_metrics
    assert "pct_needed_to_rth" in packet.derived_metrics
    assert "rth_reserve_margin_pct" in packet.derived_metrics


def test_telemetry_history_buffer_eviction():
    processor = TelemetryProcessor(max_history_size=5)
    state = DroneState(x=50.0, y=50.0, z=20.0)

    for i in range(10):
        state.x = float(i * 10)
        processor.process_and_store(state, {}, {}, {})

    # Buffer should contain at most 5 elements
    history = processor.get_recent_history(10)
    assert len(history) == 5
    # The last element should have x = 90.0
    assert history[-1]["drone"]["x"] == 90.0
    assert history[0]["drone"]["x"] == 50.0


def test_time_series_extraction():
    processor = TelemetryProcessor(max_history_size=20)
    state = DroneState(z=10.0, battery_percentage=98.0)

    for i in range(5):
        state.z += 5.0
        state.battery_percentage -= 1.0
        processor.process_and_store(state, {}, {}, {})

    alt_series = processor.get_time_series_metric("drone.z", count=5)
    assert len(alt_series) == 5
    assert alt_series[-1]["value"] == 35.0

    bat_series = processor.get_time_series_metric("drone.battery_percentage", count=5)
    assert len(bat_series) == 5
    assert bat_series[-1]["value"] == 93.0
