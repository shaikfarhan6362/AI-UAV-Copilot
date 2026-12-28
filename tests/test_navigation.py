"""
Unit tests for Autonomous Navigation, A* Pathfinding,
and Dynamic Obstacle Avoidance.
"""

import pytest
import math
from backend.navigation.obstacle import Obstacle
from backend.navigation.grid_map import GridMap
from backend.navigation.astar import AStarPlanner
from backend.navigation.route_manager import RouteManager
from backend.simulation.drone_state import DroneState, FlightMode


def test_obstacle_collision_detection():
    obs = Obstacle(id="obs-1", x=100.0, y=100.0, radius=20.0, safety_buffer=10.0)

    # Point directly at center
    assert obs.contains_point(100.0, 100.0, 30.0, with_buffer=True) is True
    assert obs.contains_point(100.0, 100.0, 30.0, with_buffer=False) is True

    # Point at 25m (inside buffer of 30m, but outside base radius of 20m)
    assert obs.contains_point(125.0, 100.0, 30.0, with_buffer=True) is True
    assert obs.contains_point(125.0, 100.0, 30.0, with_buffer=False) is False

    # Point at 40m (completely outside)
    assert obs.contains_point(140.0, 100.0, 30.0, with_buffer=True) is False

    # Segment intersection
    # Line passing straight through center: (50, 100) to (150, 100)
    assert obs.intersects_segment((50.0, 100.0), (150.0, 100.0), 30.0, with_buffer=True) is True
    # Line passing safely clear: (50, 150) to (150, 150)
    assert obs.intersects_segment((50.0, 150.0), (150.0, 150.0), 30.0, with_buffer=True) is False


def test_astar_pathfinding_around_obstacle():
    grid_map = GridMap(width_m=500.0, height_m=500.0, resolution_m=10.0)
    # Place an obstacle directly in the center
    obs = Obstacle(id="obs-block", x=250.0, y=250.0, radius=40.0, safety_buffer=15.0)
    grid_map.update_obstacles([obs], flight_altitude=30.0)

    planner = AStarPlanner(grid_map)
    start = (100.0, 250.0)
    goal = (400.0, 250.0)

    path = planner.plan(start, goal, altitude_m=30.0)
    assert path is not None
    assert len(path) >= 2
    assert path[0][:2] == start
    assert path[-1][:2] == goal

    # CRITICAL TEST: Drone path must NEVER penetrate obstacle volume
    for i in range(len(path) - 1):
        p1 = (path[i][0], path[i][1])
        p2 = (path[i + 1][0], path[i + 1][1])
        # Segment cannot intersect base obstacle
        assert obs.intersects_segment(p1, p2, 30.0, with_buffer=False) is False


def test_dynamic_obstacle_avoidance_and_rerouting():
    mgr = RouteManager(world_width=1000.0, world_height=1000.0)
    start = (100.0, 100.0)
    dest = (500.0, 100.0)

    # Clear default obstacles for a clean baseline path
    mgr.obstacles = []
    mgr.set_mission(start, dest, altitude=35.0)
    assert len(mgr.active_route) >= 2
    assert mgr.is_mission_active is True

    # Drone starts at (100, 100)
    state = DroneState(x=100.0, y=100.0, z=35.0, flight_mode=FlightMode.WAYPOINT_NAV)

    # Advance drone forward to (140, 100)
    state.x = 140.0
    state.y = 100.0
    mgr.update(state, dt=0.1)

    # Now dynamically inject an obstacle at (180, 100) directly in front of drone!
    dyn_obs = mgr.add_dynamic_obstacle(x=180.0, y=100.0, radius=25.0, safety_buffer=10.0)

    # Next update loop must sense the dynamic obstacle and trigger an immediate reroute
    alert = mgr.update(state, dt=0.1)

    assert alert is not None
    assert alert["event"] == "OBSTACLE_REROUTE"
    assert alert["obstacle_id"] == dyn_obs.id
    assert len(mgr.reroute_history) == 1
    # Active route must now have altered path points to avoid obstacle
    assert mgr.active_route != mgr.original_route

    # Check new route segments do not penetrate the new dynamic obstacle
    for i in range(len(mgr.active_route) - 1):
        p1 = (mgr.active_route[i][0], mgr.active_route[i][1])
        p2 = (mgr.active_route[i + 1][0], mgr.active_route[i + 1][1])
        assert dyn_obs.intersects_segment(p1, p2, 35.0, with_buffer=False) is False


def test_return_to_home_navigation():
    mgr = RouteManager(world_width=1000.0, world_height=1000.0)
    state = DroneState(x=600.0, y=600.0, z=35.0, home_x=50.0, home_y=50.0, flight_mode=FlightMode.HOLD)

    success = mgr.initiate_return_to_home(state, safe_altitude=40.0)
    assert success is True
    assert state.flight_mode == FlightMode.RTH
    assert mgr.is_mission_active is True
    assert len(mgr.active_route) >= 2
    # Target should be steering back towards home
    assert mgr.active_route[-1][0] == 50.0
    assert mgr.active_route[-1][1] == 50.0
