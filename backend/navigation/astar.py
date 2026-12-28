"""
A* Pathfinding Algorithm with Path Smoothing.
Finds optimal, collision-free waypoint routes on the occupancy grid,
and smoothes them using line-of-sight shortcutting.
"""

import heapq
import math
from typing import List, Tuple, Optional, Dict, Set
from backend.navigation.grid_map import GridMap


class AStarPlanner:
    def __init__(self, grid_map: GridMap):
        self.grid_map = grid_map

    def plan(
        self,
        start_pos: Tuple[float, float],
        goal_pos: Tuple[float, float],
        altitude_m: float = 35.0,
    ) -> Optional[List[Tuple[float, float, float]]]:
        """
        Finds a collision-free 3D path from start_pos to goal_pos.
        Returns a smoothed list of waypoints [(x, y, z), ...].
        """
        start_gx, start_gy = self.grid_map.world_to_grid(*start_pos)
        goal_gx, goal_gy = self.grid_map.world_to_grid(*goal_pos)

        # Quick check: if start or goal is inside an obstacle cell, find nearest walkable cell
        if not self.grid_map.is_walkable(start_gx, start_gy):
            start_gx, start_gy = self._find_nearest_walkable(start_gx, start_gy)
        if not self.grid_map.is_walkable(goal_gx, goal_gy):
            goal_gx, goal_gy = self._find_nearest_walkable(goal_gx, goal_gy)

        # If direct line of sight is clear, return direct route!
        if self.grid_map.line_of_sight(start_pos, goal_pos, altitude_m):
            return [(start_pos[0], start_pos[1], altitude_m), (goal_pos[0], goal_pos[1], altitude_m)]

        # 8-connected grid directions: (dx, dy, cost)
        SQRT2 = math.sqrt(2.0)
        neighbors = [
            (1, 0, 1.0),
            (-1, 0, 1.0),
            (0, 1, 1.0),
            (0, -1, 1.0),
            (1, 1, SQRT2),
            (1, -1, SQRT2),
            (-1, 1, SQRT2),
            (-1, -1, SQRT2),
        ]

        def heuristic(gx: int, gy: int) -> float:
            dx = gx - goal_gx
            dy = gy - goal_gy
            return math.sqrt(dx * dx + dy * dy)

        # Priority queue entries: (f_score, tie_breaker, (gx, gy))
        counter = 0
        open_set: List[Tuple[float, int, Tuple[int, int]]] = []
        heapq.heappush(open_set, (heuristic(start_gx, start_gy), counter, (start_gx, start_gy)))

        came_from: Dict[Tuple[int, int], Tuple[int, int]] = {}
        g_score: Dict[Tuple[int, int], float] = {(start_gx, start_gy): 0.0}
        closed_set: Set[Tuple[int, int]] = set()

        goal_found = False

        while open_set:
            _, _, current = heapq.heappop(open_set)

            if current in closed_set:
                continue
            closed_set.add(current)

            if current == (goal_gx, goal_gy):
                goal_found = True
                break

            cgx, cgy = current
            current_g = g_score[current]

            for dx, dy, move_cost in neighbors:
                ngx = cgx + dx
                ngy = cgy + dy
                neighbor = (ngx, ngy)

                if not self.grid_map.is_walkable(ngx, ngy) or neighbor in closed_set:
                    continue

                # Diagonal corner-cutting prevention
                if dx != 0 and dy != 0:
                    if not self.grid_map.is_walkable(cgx + dx, cgy) or not self.grid_map.is_walkable(cgx, cgy + dy):
                        continue

                tentative_g = current_g + move_cost
                if tentative_g < g_score.get(neighbor, float("inf")):
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    f = tentative_g + heuristic(ngx, ngy)
                    counter += 1
                    heapq.heappush(open_set, (f, counter, neighbor))

        if not goal_found:
            return None

        # Reconstruct path
        path_grid: List[Tuple[int, int]] = [(goal_gx, goal_gy)]
        curr = (goal_gx, goal_gy)
        while curr in came_from:
            curr = came_from[curr]
            path_grid.append(curr)
        path_grid.reverse()

        # Convert to world coordinates
        raw_world_path: List[Tuple[float, float]] = [start_pos]
        for gx, gy in path_grid[1:-1]:
            raw_world_path.append(self.grid_map.grid_to_world(gx, gy))
        raw_world_path.append(goal_pos)

        # Smooth path using Line-of-Sight String Pulling
        smoothed_path = self._smooth_path(raw_world_path, altitude_m)
        return [(p[0], p[1], altitude_m) for p in smoothed_path]

    def _smooth_path(
        self,
        raw_path: List[Tuple[float, float]],
        altitude_m: float,
    ) -> List[Tuple[float, float]]:
        """Removes unnecessary intermediate waypoints using line-of-sight checks."""
        if len(raw_path) <= 2:
            return raw_path

        smoothed = [raw_path[0]]
        current_idx = 0

        while current_idx < len(raw_path) - 1:
            furthest_visible_idx = current_idx + 1
            # Look ahead as far as possible
            for lookahead_idx in range(len(raw_path) - 1, current_idx, -1):
                if self.grid_map.line_of_sight(raw_path[current_idx], raw_path[lookahead_idx], altitude_m):
                    furthest_visible_idx = lookahead_idx
                    break

            smoothed.append(raw_path[furthest_visible_idx])
            current_idx = furthest_visible_idx

        return smoothed

    def _find_nearest_walkable(self, gx: int, gy: int) -> Tuple[int, int]:
        """BFS search for nearest free cell if start/goal touches obstacle."""
        for r in range(1, 15):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    cand_x = gx + dx
                    cand_y = gy + dy
                    if self.grid_map.is_walkable(cand_x, cand_y):
                        return cand_x, cand_y
        return gx, gy
