"""
UAV Physics & Kinematics Engine.
Calculates realistic 3D acceleration, velocity integration, drag,
wind drift, battery electrochemical discharge, and GPS projection.
"""

import math
import random
from typing import Tuple
from config.simulation_config import (
    DRONE_CONFIG,
    BATTERY_CONFIG,
    NAV_CONFIG,
    SAFETY_LIMITS,
)
from backend.simulation.drone_state import DroneState, FlightMode, GPSStatus, FailureType


# Constants for GPS spherical projection (WGS-84 local approximation)
REF_LAT = 37.7749
REF_LON = -122.4194
METERS_PER_DEG_LAT = 111139.0
METERS_PER_DEG_LON = 111139.0 * math.cos(math.radians(REF_LAT))
GRAVITY = 9.80665
AIR_DENSITY = 1.225  # kg/m^3


class PhysicsEngine:
    def __init__(self):
        self.drone_config = DRONE_CONFIG
        self.battery_config = BATTERY_CONFIG
        self.nav_config = NAV_CONFIG

    def update_kinematics(self, state: DroneState, dt: float) -> None:
        """
        Integrates position, velocity, and attitude based on target commands,
        physical limits, aerodynamic drag, and environmental winds.
        """
        # Ground check
        if state.z <= 0.0 and state.flight_mode in (FlightMode.IDLE, FlightMode.LANDING):
            state.z = 0.0
            state.vx = 0.0
            state.vy = 0.0
            state.vz = 0.0
            state.ax = 0.0
            state.ay = 0.0
            state.az = 0.0
            state.pitch_deg = 0.0
            state.roll_deg = 0.0
            if state.flight_mode == FlightMode.LANDING:
                state.flight_mode = FlightMode.IDLE
            return

        # 1. Target vector towards current waypoint or hold position
        dx = state.target_x - state.x
        dy = state.target_y - state.y
        dz = state.target_z - state.z
        dist_horizontal = math.sqrt(dx * dx + dy * dy)

        # 2. Desired velocity generation with smooth arrival deceleration
        desired_vx = 0.0
        desired_vy = 0.0
        desired_vz = 0.0

        if state.flight_mode in (FlightMode.WAYPOINT_NAV, FlightMode.AVOIDANCE, FlightMode.RTH, FlightMode.TAKEOFF):
            if dist_horizontal > 0.05:
                # Deceleration ramp when approaching waypoint within braking distance
                braking_dist = (self.drone_config.cruise_speed_ms ** 2) / (2.0 * self.drone_config.max_horizontal_accel_ms2)
                if dist_horizontal < braking_dist:
                    target_speed = max(0.5, self.drone_config.cruise_speed_ms * (dist_horizontal / braking_dist))
                else:
                    target_speed = self.drone_config.cruise_speed_ms

                desired_vx = (dx / dist_horizontal) * target_speed
                desired_vy = (dy / dist_horizontal) * target_speed

            # Vertical velocity command
            if abs(dz) > 0.1:
                if dz > 0:
                    desired_vz = min(self.drone_config.max_climb_speed_ms, dz * 0.8)
                else:
                    desired_vz = max(-self.drone_config.max_descent_speed_ms, dz * 0.8)

        elif state.flight_mode == FlightMode.TAKEOFF:
            # Vertical climb to target altitude, then transition to WAYPOINT_NAV
            desired_vx = 0.0
            desired_vy = 0.0
            if dz > 0.1:
                desired_vz = min(self.drone_config.max_climb_speed_ms, dz * 0.8)
            else:
                desired_vz = 0.0
                state.flight_mode = FlightMode.WAYPOINT_NAV

        elif state.flight_mode == FlightMode.LANDING:
            desired_vx = 0.0
            desired_vy = 0.0
            desired_vz = -1.2  # Gentle controlled descent
            if state.z <= 0.1:
                state.z = 0.0
                state.flight_mode = FlightMode.IDLE

        elif state.flight_mode == FlightMode.EMERGENCY_LAND:
            desired_vx = 0.0
            desired_vy = 0.0
            desired_vz = -2.5  # Rapid descent to ground

        elif state.flight_mode == FlightMode.HOLD:
            desired_vx = 0.0
            desired_vy = 0.0
            desired_vz = 0.0

        # 3. Simulate Failures / Injections
        # Fault: ALTITUDE ANOMALY (e.g. uncommanded descent / loss of lift)
        if FailureType.ALTITUDE_ANOMALY.value in state.active_failures:
            # Force uncommanded rapid descent
            desired_vz = -4.2

        # 4. Accelerations & Rate Limits
        dvx = desired_vx - state.vx
        dvy = desired_vy - state.vy
        dvz = desired_vz - state.vz

        # Clamp horizontal acceleration
        target_ax = dvx / dt
        target_ay = dvy / dt
        horiz_accel = math.sqrt(target_ax * target_ax + target_ay * target_ay)
        if horiz_accel > self.drone_config.max_horizontal_accel_ms2:
            scale = self.drone_config.max_horizontal_accel_ms2 / horiz_accel
            state.ax = target_ax * scale
            state.ay = target_ay * scale
        else:
            state.ax = target_ax
            state.ay = target_ay

        # Clamp vertical acceleration
        target_az = dvz / dt
        state.az = max(
            -self.drone_config.max_vertical_accel_ms2,
            min(self.drone_config.max_vertical_accel_ms2, target_az)
        )

        # 5. Wind disturbance
        # Convert wind speed & meteorological direction (from which wind blows) to vector
        wind_rad = math.radians(state.wind_direction_deg)
        wind_vx = -state.wind_speed_ms * math.sin(wind_rad)
        wind_vy = -state.wind_speed_ms * math.cos(wind_rad)

        # If HIGH_WIND fault is injected, amplify wind disturbance and introduce turbulence
        if FailureType.HIGH_WIND.value in state.active_failures:
            gust_factor = 1.0 + 0.3 * math.sin(state.total_flight_time_s * 2.0)
            wind_vx *= gust_factor
            wind_vy *= gust_factor
            # Uncompensated drift component
            state.ax += (wind_vx * 0.15)
            state.ay += (wind_vy * 0.15)

        # 6. Integrate Velocity
        state.vx += state.ax * dt
        state.vy += state.ay * dt
        state.vz += state.az * dt

        # Enforce physical max velocity clamps
        current_h_speed = math.sqrt(state.vx * state.vx + state.vy * state.vy)
        if current_h_speed > self.drone_config.max_horizontal_speed_ms:
            scale = self.drone_config.max_horizontal_speed_ms / current_h_speed
            state.vx *= scale
            state.vy *= scale

        state.vz = max(
            -self.drone_config.max_descent_speed_ms * 1.5,
            min(self.drone_config.max_climb_speed_ms, state.vz)
        )

        # 7. Integrate Position
        state.x += state.vx * dt
        state.y += state.vy * dt
        state.z += state.vz * dt

        # Ground boundary
        if state.z < 0.0:
            state.z = 0.0
            state.vz = 0.0

        # Total distance metric
        step_dist = math.sqrt((state.vx * dt) ** 2 + (state.vy * dt) ** 2 + (state.vz * dt) ** 2)
        state.total_distance_traveled_m += step_dist
        state.total_flight_time_s += dt

        # 8. Attitude Dynamics
        # Smoothly update Heading towards velocity vector if moving
        if current_h_speed > 0.4:
            # Aeronautical convention: 0 deg = North (+Y), 90 deg = East (+X)
            target_heading = (math.degrees(math.atan2(state.vx, state.vy)) + 360.0) % 360.0
            heading_diff = (target_heading - state.heading_deg + 180.0) % 360.0 - 180.0
            max_turn = self.drone_config.max_turn_rate_degs * dt
            if abs(heading_diff) <= max_turn:
                state.heading_deg = target_heading
            else:
                state.heading_deg = (state.heading_deg + math.copysign(max_turn, heading_diff) + 360.0) % 360.0

        # Tilt angles (Pitch & Roll) estimated from horizontal acceleration
        # +pitch is nose up (decelerating or moving backward), -pitch is nose down (accelerating forward)
        pitch_target = -math.degrees(math.atan2(state.ay, GRAVITY))
        roll_target = math.degrees(math.atan2(state.ax, GRAVITY))
        state.pitch_deg = max(-30.0, min(30.0, pitch_target))
        state.roll_deg = max(-30.0, min(30.0, roll_target))

        # 9. Update GPS projection
        self._update_gps(state)

        # 10. Update Battery discharge
        self._update_battery(state, dt)

        # 11. Update Comms status
        self._update_comms(state)

    def _update_gps(self, state: DroneState) -> None:
        """Projects local X/Y to Latitude/Longitude and simulates GPS degradation."""
        if FailureType.GPS_FAILURE.value in state.active_failures:
            state.gps_status = GPSStatus.NO_FIX
            state.gps_satellites = 0
            state.gps_hdop = 99.9
            state.gps_signal_strength_pct = 0.0
            # Frozen or drifted GPS coordinates
            return

        # Normal GPS fix
        state.gps_status = GPSStatus.FIX_3D
        state.gps_satellites = 12
        state.gps_hdop = 0.85 + 0.1 * math.sin(state.total_flight_time_s * 0.1)
        state.gps_signal_strength_pct = 95.0 + 4.0 * math.cos(state.total_flight_time_s * 0.05)

        # Equirectangular local projection
        d_lat = state.y / METERS_PER_DEG_LAT
        d_lon = state.x / METERS_PER_DEG_LON
        state.latitude = REF_LAT + d_lat
        state.longitude = REF_LON + d_lon

    def _update_battery(self, state: DroneState, dt: float) -> None:
        """
        Physics-grounded electrochemical battery consumption model.
        Power = Base Electronics + Thrust Power (Hover + Acceleration) + Drag.
        """
        if state.z <= 0.0 and state.flight_mode == FlightMode.IDLE:
            # Drone is disarmed / idle on ground
            power_w = self.battery_config.base_idle_power_w
        else:
            # Total thrust vector required to counter gravity and accelerate
            thrust_vert = GRAVITY + state.az
            thrust_horiz = math.sqrt(state.ax * state.ax + state.ay * state.ay)
            total_thrust_g = math.sqrt(thrust_vert * thrust_vert + thrust_horiz * thrust_horiz) / GRAVITY
            total_thrust_g = max(0.2, total_thrust_g)

            # Induced hover power scales with thrust^(3/2) by momentum theory
            thrust_power = self.battery_config.hover_power_w * (total_thrust_g ** 1.5)

            # Aerodynamic parasite power
            speed = state.horizontal_speed
            aero_power = 0.5 * AIR_DENSITY * self.drone_config.drag_coefficient * 0.1 * (speed ** 3)

            power_w = self.battery_config.base_idle_power_w + thrust_power + aero_power

        # Injected failure: LOW_BATTERY accelerates depletion rate
        if FailureType.LOW_BATTERY.value in state.active_failures:
            power_w *= 14.0  # Rapid drain simulation

        state.power_consumption_w = power_w

        # Instantaneous current: I = P / V
        current_a = power_w / max(10.0, state.battery_voltage)
        state.battery_current_a = current_a

        # Increment consumed milliampere-hours
        d_mah = (current_a * dt / 3600.0) * 1000.0
        state.battery_consumed_mah += d_mah

        # Update remaining percentage
        pct = max(0.0, 100.0 * (1.0 - state.battery_consumed_mah / self.battery_config.capacity_mah))
        state.battery_percentage = pct

        # Non-linear 4S LiPo discharge voltage curve
        v_cut = self.battery_config.cutoff_voltage
        v_full = self.battery_config.fully_charged_voltage
        soc = pct / 100.0
        # Typical LiPo open-circuit voltage profile
        ocv = v_cut + (v_full - v_cut) * (soc ** 0.4)
        # Voltage sag under internal resistance load (R_int ~ 0.04 ohm)
        v_sag = current_a * 0.035
        state.battery_voltage = max(v_cut, ocv - v_sag)

        # Estimate remaining flight time
        if power_w > 10.0 and pct > 0.1:
            remaining_mah = self.battery_config.capacity_mah * (pct / 100.0)
            avg_current = current_a
            state.estimated_flight_time_remaining_s = max(0.0, (remaining_mah / (avg_current * 1000.0)) * 3600.0)
        else:
            state.estimated_flight_time_remaining_s = 0.0

    def _update_comms(self, state: DroneState) -> None:
        """Simulates RF telemetry link signal propagation and loss."""
        if FailureType.COMM_LOSS.value in state.active_failures:
            state.comm_connected = False
            state.comm_rssi_dbm = -115.0
            state.comm_packet_loss_pct = 100.0
            return

        # Signal attenuation with distance to ground station (at home position)
        dist = state.distance_to_home
        # Free-space path loss approximation: -38 dBm at 10m, decaying with log10(dist)
        rssi = -38.0 - 20.0 * math.log10(max(10.0, dist) / 10.0)
        state.comm_rssi_dbm = max(-105.0, min(-30.0, rssi))
        state.comm_connected = state.comm_rssi_dbm > -100.0
        state.comm_packet_loss_pct = min(100.0, max(0.1, (100.0 - abs(state.comm_rssi_dbm)) * 0.05))
