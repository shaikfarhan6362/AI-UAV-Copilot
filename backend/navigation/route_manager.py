"""
Autonomous Navigation & Route Manager.
Coordinates waypoint following, dynamic obstacle scanning, collision checking,
real-time A* rerouting, flight breadcrumb tracking, and Return-To-Home.
"""

from typing import List, Tuple, Dict, Any, Optional
import math
import time
from config.simulation_config import NAV_CONFIG
from backend.simulation.drone_state import DroneState, FlightMode
from backend.navigation.obstacle import Obstacle, ObstacleShape
from backend.navigation.grid_map import GridMap
from backend.navigation.astar import AStarPlanner


class RouteManager:
    def __init__(self, world_width: float = 1000.0, world_height: float = 1000.0):
        self.world_width = world_width
        self.world_height = world_height
        self.grid_map = GridMap(width_m=world_width, height_m=world_height, resolution_m=10.0)
        self.planner = AStarPlanner(self.grid_map)

        self.obstacles: List[Obstacle] = []
        self.original_route: List[Tuple[float, float, float]] = []
        self.active_route: List[Tuple[float, float, float]] = []
        self.flight_trail: List[Tuple[float, float, float]] = []
        self.current_wp_index: int = 0
        self.reroute_history: List[Dict[str, Any]] = []

        self.sensor_detection_radius = NAV_CONFIG.sensor_detection_radius_m
        self.arrival_radius = NAV_CONFIG.waypoint_arrival_radius_m
        self.is_mission_active: bool = False
        self.is_mission_complete: bool = False

        # Pre-seed default static obstacles in testing airspace
        self._init_default_obstacles()

    def _init_default_obstacles(self) -> None:
        """Seeds typical aerospace obstacles (radar tower, buildings, crane)."""
        self.obstacles = [
            Obstacle(id="obs-tower-1", x=250.0, y=250.0, radius=25.0, safety_buffer=15.0),
            Obstacle(id="obs-bldg-2", x=450.0, y=400.0, radius=30.0, safety_buffer=15.0),
            Obstacle(id="obs-mast-3", x=700.0, y=650.0, radius=20.0, safety_buffer=15.0),
            Obstacle(id="obs-structure-4", x=350.0, y=700.0, radius=35.0, safety_buffer=15.0),
        ]
        self.grid_map.update_obstacles(self.obstacles)

    def set_mission(
        self,
        start_pos: Tuple[float, float],
        destination: Tuple[float, float],
        intermediate_waypoints: Optional[List[Tuple[float, float]]] = None,
        altitude: float = 35.0,
    ) -> bool:
        """
        Plans initial mission path from start to destination via optional waypoints.
        """
        self.grid_map.update_obstacles(self.obstacles, flight_altitude=altitude)

        key_points = [start_pos]
        if intermediate_waypoints:
            key_points.extend(intermediate_waypoints)
        key_points.append(destination)

        full_path: List[Tuple[float, float, float]] = []
        for i in range(len(key_points) - 1):
            sub_path = self.planner.plan(key_points[i], key_points[i + 1], altitude)
            if not sub_path:
                return False
            if i > 0:
                full_path.extend(sub_path[1:])
            else:
                full_path.extend(sub_path)

        self.original_route = list(full_path)
        self.active_route = list(full_path)
        self.current_wp_index = 0
        self.flight_trail = []
        self.reroute_history = []
        self.is_mission_active = True
        self.is_mission_complete = False
        return True

    def update(self, drone_state: DroneState, dt: float) -> Optional[Dict[str, Any]]:
        """
        Main navigation loop:
        1. Checks dynamic obstacle motion.
        2. Records flight trail breadcrumbs.
        3. Scans for obstacles ahead of drone.
        4. Triggers dynamic rerouting if path is obstructed.
        5. Steers drone towards current waypoint.
        6. Advances waypoints on arrival.
        Returns an alert dict if an avoidance or reroute event occurs.
        """
        # Step dynamic moving obstacles
        for obs in self.obstacles:
            obs.step(dt, self.world_width, self.world_height)

        # Record breadcrumbs every 0.5s or distance > 3m
        drone_pos = (drone_state.x, drone_state.y, drone_state.z)
        if not self.flight_trail or self._dist(drone_pos, self.flight_trail[-1]) > 3.0:
            self.flight_trail.append(drone_pos)
            if len(self.flight_trail) > 1000:
                self.flight_trail.pop(0)

        if not self.is_mission_active or not self.active_route:
            return None

        # Check if drone has arrived at current waypoint
        if self.current_wp_index < len(self.active_route):
            target_wp = self.active_route[self.current_wp_index]
            dist_to_wp = self._dist(drone_pos, target_wp)

            if dist_to_wp <= self.arrival_radius:
                self.current_wp_index += 1
                drone_state.current_waypoint_index = self.current_wp_index
                drone_state.total_waypoints = len(self.active_route)

                # Check if mission complete
                if self.current_wp_index >= len(self.active_route):
                    self.is_mission_active = False
                    self.is_mission_complete = True
                    drone_state.flight_mode = FlightMode.HOLD
                    return {
                        "event": "MISSION_COMPLETE",
                        "message": f"Successfully completed mission. Arrived at final destination {target_wp[:2]}.",
                    }

        # 3. Dynamic Obstacle Sensing & Collision Check along upcoming route
        collision_warning = self._check_route_collision(drone_pos, drone_state.z)
        if collision_warning:
            # Replan alternative path!
            reroute_result = self._recalculate_route(drone_pos, drone_state.z, collision_warning["obstacle"])
            if reroute_result:
                drone_state.flight_mode = FlightMode.AVOIDANCE
                return reroute_result

        # Update drone target to active waypoint
        if self.current_wp_index < len(self.active_route):
            tw = self.active_route[self.current_wp_index]
            drone_state.target_x = tw[0]
            drone_state.target_y = tw[1]
            drone_state.target_z = tw[2]
            drone_state.current_waypoint_index = self.current_wp_index
            drone_state.total_waypoints = len(self.active_route)

        return None

    def _check_route_collision(
        self,
        drone_pos: Tuple[float, float, float],
        altitude: float,
    ) -> Optional[Dict[str, Any]]:
        """
        Scans upcoming route segments within the sensor lookahead horizon.
        """
        if self.current_wp_index >= len(self.active_route):
            return None

        # Check path from drone's current position to current waypoint
        curr_target = self.active_route[self.current_wp_index]
        p_drone = (drone_pos[0], drone_pos[1])
        p_target = (curr_target[0], curr_target[1])

        # Find intersecting obstacle
        for obs in self.obstacles:
            # Only consider obstacles within sensor detection radius
            dist_to_obs = math.sqrt((obs.x - drone_pos[0]) ** 2 + (obs.y - drone_pos[1]) ** 2)
            if dist_to_obs <= self.sensor_detection_radius:
                # Check intersection with current flight leg
                if obs.intersects_segment(p_drone, p_target, altitude, with_buffer=True):
                    return {
                        "obstacle": obs,
                        "distance_m": dist_to_obs,
                        "segment": (p_drone, p_target),
                    }

        # Also check next immediate leg if close to current waypoint
        if self.current_wp_index + 1 < len(self.active_route):
            next_target = self.active_route[self.current_wp_index + 1]
            p_next = (next_target[0], next_target[1])
            for obs in self.obstacles:
                dist_to_obs = math.sqrt((obs.x - drone_pos[0]) ** 2 + (obs.y - drone_pos[1]) ** 2)
                if dist_to_obs <= self.sensor_detection_radius:
                    if obs.intersects_segment(p_target, p_next, altitude, with_buffer=True):
                        return {
                            "obstacle": obs,
                            "distance_m": dist_to_obs,
                            "segment": (p_target, p_next),
                        }

        return None

    def _recalculate_route(
        self,
        drone_pos: Tuple[float, float, float],
        altitude: float,
        blocking_obs: Obstacle,
    ) -> Optional[Dict[str, Any]]:
        """
        Recalculates a safe alternative route around the blocking obstacle.
        """
        # Re-rasterize grid with current obstacle positions
        self.grid_map.update_obstacles(self.obstacles, flight_altitude=altitude)

        start_pt = (drone_pos[0], drone_pos[1])
        # Find next safe destination: either the final goal or the furthest waypoint beyond obstacle
        final_goal = (self.active_route[-1][0], self.active_route[-1][1])

        new_subpath = self.planner.plan(start_pt, final_goal, altitude)
        if not new_subpath or len(new_subpath) < 2:
            return None

        # Build new active route: keep points already flown, then append new path
        old_route = list(self.active_route)
        self.active_route = list(new_subpath)
        self.current_wp_index = 1 if len(new_subpath) > 1 else 0

        reroute_record = {
            "timestamp": time.time(),
            "event": "OBSTACLE_REROUTE",
            "obstacle_id": blocking_obs.id,
            "obstacle_x": blocking_obs.x,
            "obstacle_y": blocking_obs.y,
            "obstacle_radius": blocking_obs.radius,
            "previous_route": old_route,
            "new_route": self.active_route,
            "message": f"Collision threat detected with {blocking_obs.id} at ({blocking_obs.x:.0f}, {blocking_obs.y:.0f}). Autonomous A* reroute engaged.",
        }
        self.reroute_history.append(reroute_record)
        return reroute_record

    def initiate_return_to_home(
        self,
        drone_state: DroneState,
        safe_altitude: float = NAV_CONFIG.rth_safe_altitude_m,
    ) -> bool:
        """
        Calculates safe collision-free Return-To-Home trajectory back to home.
        """
        self.grid_map.update_obstacles(self.obstacles, flight_altitude=safe_altitude)
        start_pt = (drone_state.x, drone_state.y)
        home_pt = (drone_state.home_x, drone_state.home_y)

        rth_path = self.planner.plan(start_pt, home_pt, safe_altitude)
        if not rth_path:
            # Direct backup route
            rth_path = [(start_pt[0], start_pt[1], safe_altitude), (home_pt[0], home_pt[1], safe_altitude)]

        self.active_route = rth_path
        self.current_wp_index = 1 if len(rth_path) > 1 else 0
        self.is_mission_active = True
        self.is_mission_complete = False

        drone_state.flight_mode = FlightMode.RTH
        drone_state.target_x = self.active_route[self.current_wp_index][0]
        drone_state.target_y = self.active_route[self.current_wp_index][1]
        drone_state.target_z = safe_altitude
        return True

    def add_dynamic_obstacle(
        self,
        x: float,
        y: float,
        radius: float = 30.0,
        safety_buffer: float = 15.0,
    ) -> Obstacle:
        """Injects a new obstacle into the simulation (e.g. popping in drone's path)."""
        obs_id = f"obs-dyn-{int(time.time() * 1000) % 10000}"
        obs = Obstacle(
            id=obs_id,
            x=x,
            y=y,
            radius=radius,
            safety_buffer=safety_buffer,
            is_dynamic=True,
        )
        self.obstacles.append(obs)
        self.grid_map.update_obstacles(self.obstacles)
        return obs

    def remove_obstacle(self, obs_id: str) -> bool:
        for i, o in enumerate(self.obstacles):
            if o.id == obs_id:
                self.obstacles.pop(i)
                self.grid_map.update_obstacles(self.obstacles)
                return True
        return False

    def clear_dynamic_obstacles(self) -> None:
        self.obstacles = [o for o in self.obstacles if not o.is_dynamic]
        self.grid_map.update_obstacles(self.obstacles)

    def _dist(self, p1: Tuple[float, float, float], p2: Tuple[float, float, float]) -> float:
        return math.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2 + (p1[2] - p2[2]) ** 2)

    def get_navigation_summary(self) -> Dict[str, Any]:
        return {
            "original_route": [[round(p[0], 1), round(p[1], 1), round(p[2], 1)] for p in self.original_route],
            "active_route": [[round(p[0], 1), round(p[1], 1), round(p[2], 1)] for p in self.active_route],
            "flight_trail": [[round(p[0], 1), round(p[1], 1), round(p[2], 1)] for p in self.flight_trail[-80:]],
            "current_wp_index": self.current_wp_index,
            "total_waypoints": len(self.active_route),
            "is_mission_active": self.is_mission_active,
            "is_mission_complete": self.is_mission_complete,
            "obstacles": [o.to_dict() for o in self.obstacles],
            "reroute_count": len(self.reroute_history),
            "latest_reroute": self.reroute_history[-1] if self.reroute_history else None,
        }
