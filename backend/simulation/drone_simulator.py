"""
UAV Simulator Controller.
Coordinates physics updates, navigation commands, failure injection,
and lifecycle management (arm, takeoff, hold, land, reset).
"""

import time
from typing import Set, Optional, Dict, Any
from config.simulation_config import SIM_CONFIG, DRONE_CONFIG, NAV_CONFIG
from backend.simulation.drone_state import DroneState, FlightMode, FailureType
from backend.simulation.physics_engine import PhysicsEngine


class DroneSimulator:
    def __init__(self, initial_x: float = 50.0, initial_y: float = 50.0, initial_z: float = 0.0):
        self.initial_x = initial_x
        self.initial_y = initial_y
        self.initial_z = initial_z
        self.physics = PhysicsEngine()
        self.state = DroneState(
            x=initial_x,
            y=initial_y,
            z=initial_z,
            home_x=initial_x,
            home_y=initial_y,
            home_z=initial_z,
            target_x=initial_x,
            target_y=initial_y,
            target_z=initial_z,
        )
        self.is_paused = False
        self.speed_multiplier = 1.0

    def step(self, dt: Optional[float] = None) -> DroneState:
        """Advance the simulation by dt seconds (taking speed_multiplier into account)."""
        if self.is_paused:
            self.state.timestamp = time.time()
            return self.state

        step_dt = (dt or SIM_CONFIG.dt_seconds) * self.speed_multiplier
        self.physics.update_kinematics(self.state, step_dt)
        self.state.timestamp = time.time()
        return self.state

    def arm_and_takeoff(self, target_altitude: float = 35.0) -> bool:
        """Arm motors and initiate climb to target altitude."""
        if self.state.flight_mode not in (FlightMode.IDLE, FlightMode.HOLD):
            return False
        self.state.flight_mode = FlightMode.TAKEOFF
        self.state.target_x = self.state.x
        self.state.target_y = self.state.y
        self.state.target_z = target_altitude
        return True

    def set_target(self, x: float, y: float, z: float, mode: FlightMode = FlightMode.WAYPOINT_NAV) -> None:
        """Commands drone to steer towards target location."""
        self.state.target_x = x
        self.state.target_y = y
        self.state.target_z = z
        self.state.flight_mode = mode

    def hold_position(self) -> None:
        """Commands drone to hold current position and altitude in hover."""
        self.state.flight_mode = FlightMode.HOLD
        self.state.target_x = self.state.x
        self.state.target_y = self.state.y
        self.state.target_z = self.state.z
        self.state.vx = 0.0
        self.state.vy = 0.0
        self.state.vz = 0.0

    def return_to_home(self) -> None:
        """Engages Return-To-Home mode to fly back to home position."""
        self.state.flight_mode = FlightMode.RTH
        # Maintain or climb to safe RTH altitude if lower
        rth_alt = max(self.state.z, NAV_CONFIG.rth_safe_altitude_m)
        self.state.target_x = self.state.home_x
        self.state.target_y = self.state.home_y
        self.state.target_z = rth_alt

    def land(self) -> None:
        """Engages controlled descent and landing."""
        self.state.flight_mode = FlightMode.LANDING
        self.state.target_z = 0.0

    def emergency_stop(self) -> None:
        """Cuts motor power immediately."""
        self.state.flight_mode = FlightMode.EMERGENCY_STOP
        self.state.target_z = 0.0
        self.state.vx = 0.0
        self.state.vy = 0.0
        self.state.vz = -5.0

    def reset(self) -> None:
        """Restores drone state to original starting configuration."""
        self.state = DroneState(
            x=self.initial_x,
            y=self.initial_y,
            z=self.initial_z,
            home_x=self.initial_x,
            home_y=self.initial_y,
            home_z=self.initial_z,
            target_x=self.initial_x,
            target_y=self.initial_y,
            target_z=self.initial_z,
        )
        self.is_paused = False
        self.speed_multiplier = 1.0

    def pause(self) -> None:
        self.is_paused = True

    def resume(self) -> None:
        self.is_paused = False

    def set_speed_multiplier(self, multiplier: float) -> None:
        self.speed_multiplier = max(0.1, min(10.0, multiplier))

    def inject_failure(self, failure_type: str) -> bool:
        """Injects a failure condition into the running simulation."""
        self.state.active_failures.add(failure_type)
        return True

    def clear_failure(self, failure_type: str) -> bool:
        """Clears a specific active failure condition."""
        if failure_type in self.state.active_failures:
            self.state.active_failures.remove(failure_type)
            # If low battery was removed, restore normal battery level
            if failure_type == FailureType.LOW_BATTERY.value and self.state.battery_percentage < 30.0:
                self.state.battery_percentage = 85.0
                self.state.battery_consumed_mah = (1.0 - 0.85) * self.physics.battery_config.capacity_mah
            return True
        return False

    def clear_all_failures(self) -> None:
        self.state.active_failures.clear()

    def set_wind(self, speed_ms: float, direction_deg: float) -> None:
        self.state.wind_speed_ms = max(0.0, min(30.0, speed_ms))
        self.state.wind_direction_deg = (direction_deg % 360.0)
