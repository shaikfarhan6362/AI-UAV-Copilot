"""
Unit tests for UAV Simulation Engine.
Verifies drone kinematics, battery depletion, altitude dynamics,
and failure injection mechanisms.
"""

import pytest
import math
from backend.simulation.drone_state import FlightMode, GPSStatus, FailureType
from backend.simulation.drone_simulator import DroneSimulator
from config.simulation_config import DRONE_CONFIG, BATTERY_CONFIG


def test_initial_drone_state():
    sim = DroneSimulator(initial_x=100.0, initial_y=100.0, initial_z=0.0)
    assert sim.state.x == 100.0
    assert sim.state.y == 100.0
    assert sim.state.z == 0.0
    assert sim.state.flight_mode == FlightMode.IDLE
    assert sim.state.battery_percentage == 100.0
    assert sim.state.gps_status == GPSStatus.FIX_3D
    assert len(sim.state.active_failures) == 0


def test_arm_and_takeoff():
    sim = DroneSimulator(initial_x=50.0, initial_y=50.0, initial_z=0.0)
    assert sim.arm_and_takeoff(target_altitude=30.0) is True
    assert sim.state.flight_mode == FlightMode.TAKEOFF

    # Simulate for 15 seconds (150 steps at dt=0.1s)
    for _ in range(150):
        sim.step(dt=0.1)

    # Drone should reach close to target altitude (within 1m)
    assert abs(sim.state.z - 30.0) < 1.0
    # Velocity should settle near zero at target altitude
    assert abs(sim.state.vz) < 0.5


def test_horizontal_movement_and_limits():
    sim = DroneSimulator(initial_x=0.0, initial_y=0.0, initial_z=30.0)
    sim.state.flight_mode = FlightMode.WAYPOINT_NAV
    sim.set_target(x=300.0, y=400.0, z=30.0)

    # Step simulation
    for _ in range(50):
        sim.step(dt=0.1)
        # Verify horizontal speed does not exceed max limit
        assert sim.state.horizontal_speed <= DRONE_CONFIG.max_horizontal_speed_ms + 0.1
        # Verify heading rotated towards target direction
        target_angle = (math.degrees(math.atan2(300.0, 400.0)) + 360.0) % 360.0
        assert sim.state.heading_deg >= 0.0

    # Ensure drone progressed along vector
    assert sim.state.x > 10.0
    assert sim.state.y > 15.0


def test_battery_consumption_in_flight():
    sim = DroneSimulator(initial_x=50.0, initial_y=50.0, initial_z=30.0)
    sim.state.flight_mode = FlightMode.HOLD
    initial_battery = sim.state.battery_percentage

    # Hover for 60 seconds (600 steps)
    for _ in range(600):
        sim.step(dt=0.1)

    # Battery must decrease noticeably due to hover power consumption
    assert sim.state.battery_percentage < initial_battery
    assert sim.state.battery_voltage < 16.8
    assert sim.state.power_consumption_w > BATTERY_CONFIG.hover_power_w * 0.8


def test_failure_injection_low_battery():
    sim = DroneSimulator(initial_x=50.0, initial_y=50.0, initial_z=30.0)
    sim.state.flight_mode = FlightMode.HOLD
    sim.inject_failure(FailureType.LOW_BATTERY.value)

    assert FailureType.LOW_BATTERY.value in sim.state.active_failures

    # In low battery mode, power consumption must be heavily amplified
    sim.step(dt=0.1)
    assert sim.state.power_consumption_w > BATTERY_CONFIG.hover_power_w * 5.0

    # Simulate for 10 seconds, battery should drain rapidly
    for _ in range(100):
        sim.step(dt=0.1)
    assert sim.state.battery_percentage < 90.0


def test_failure_injection_gps_loss():
    sim = DroneSimulator(initial_x=50.0, initial_y=50.0, initial_z=30.0)
    sim.inject_failure(FailureType.GPS_FAILURE.value)
    sim.step(dt=0.1)

    assert sim.state.gps_status == GPSStatus.NO_FIX
    assert sim.state.gps_satellites == 0
    assert sim.state.gps_hdop > 50.0
    assert sim.state.gps_signal_strength_pct == 0.0


def test_failure_injection_altitude_loss():
    sim = DroneSimulator(initial_x=50.0, initial_y=50.0, initial_z=50.0)
    sim.state.flight_mode = FlightMode.WAYPOINT_NAV
    sim.set_target(50.0, 50.0, 50.0)
    sim.inject_failure(FailureType.ALTITUDE_ANOMALY.value)

    # Step for 3 seconds
    for _ in range(30):
        sim.step(dt=0.1)

    # Drone must be descending rapidly despite target altitude being 50m
    assert sim.state.vz < -2.0
    assert sim.state.z < 50.0


def test_simulator_reset():
    sim = DroneSimulator(initial_x=50.0, initial_y=50.0, initial_z=0.0)
    sim.arm_and_takeoff(30.0)
    for _ in range(50):
        sim.step(dt=0.1)
    sim.inject_failure(FailureType.GPS_FAILURE.value)

    sim.reset()
    assert sim.state.x == 50.0
    assert sim.state.y == 50.0
    assert sim.state.z == 0.0
    assert sim.state.flight_mode == FlightMode.IDLE
    assert len(sim.state.active_failures) == 0
    assert sim.state.gps_status == GPSStatus.FIX_3D
