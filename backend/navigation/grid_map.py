"""
2D Occupancy Grid Map.
Manages spatial discretization, obstacle rasterization, inflation zones,
and ray casting for autonomous path planning.
"""

from typing import List, Tuple, Optional
import math
from config.simulation_config import NAV_CONFIG
from backend.navigation.obstacle import Obstacle


class GridMap:
    def __init__(
        self,
        width_m: float = NAV_CONFIG.world_width_m,
        height_m: float = NAV_CONFIG.world_height_m,
        resolution_m: float = 10.0,
    ):
        self.width_m = width_m
        self.height_m = height_m
        self.resolution_m = resolution_m
        self.cols = int(math.ceil(width_m / resolution_m))
        self.rows = int(math.ceil(height_m / resolution_m))

        # 0 = free, 1 = occupied/inflated
        self.grid = [[0 for _ in range(self.cols)] for _ in range(self.rows)]
        self.obstacles: List[Obstacle] = []

    def world_to_grid(self, x: float, y: float) -> Tuple[int, int]:
        gx = int(max(0, min(self.cols - 1, x / self.resolution_m)))
        gy = int(max(0, min(self.rows - 1, y / self.resolution_m)))
        return gx, gy

    def grid_to_world(self, gx: int, gy: int) -> Tuple[float, float]:
        x = (gx + 0.5) * self.resolution_m
        y = (gy + 0.5) * self.resolution_m
        return x, y

    def is_valid_grid(self, gx: int, gy: int) -> bool:
        return 0 <= gx < self.cols and 0 <= gy < self.rows

    def is_walkable(self, gx: int, gy: int) -> bool:
        if not self.is_valid_grid(gx, gy):
            return False
        return self.grid[gy][gx] == 0

    def update_obstacles(self, obstacles: List[Obstacle], flight_altitude: float = 30.0) -> None:
        """Rasterizes and inflates obstacles into the occupancy grid."""
        self.obstacles = obstacles
        # Reset grid to 0
        for r in range(self.rows):
            for c in range(self.cols):
                self.grid[r][c] = 0

        # Mark obstacles with safety buffer
        for obs in obstacles:
            if flight_altitude < obs.z_min or flight_altitude > obs.z_max:
                continue

            eff_r = obs.effective_radius
            min_gx, min_gy = self.world_to_grid(obs.x - eff_r, obs.y - eff_r)
            max_gx, max_gy = self.world_to_grid(obs.x + eff_r, obs.y + eff_r)

            for gy in range(min_gy, max_gy + 1):
                for gx in range(min_gx, max_gx + 1):
                    wx, wy = self.grid_to_world(gx, gy)
                    if obs.contains_point(wx, wy, flight_altitude, with_buffer=True):
                        self.grid[gy][gx] = 1

    def line_of_sight(
        self,
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        flight_altitude: float = 30.0,
    ) -> bool:
        """
        Continuous ray casting check between two world points.
        Returns True if line of sight is clear of all obstacle buffers.
        """
        for obs in self.obstacles:
            if obs.intersects_segment(p1, p2, flight_altitude, with_buffer=True):
                return False
        return True
