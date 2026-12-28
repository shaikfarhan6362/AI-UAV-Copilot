"""
Obstacle Representation and Collision Mathematics.
Supports circular and rectangular static/dynamic obstacles with safety margins.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Any, Tuple
import math


class ObstacleShape(str, Enum):
    CIRCLE = "CIRCLE"
    RECTANGLE = "RECTANGLE"


@dataclass
class Obstacle:
    id: str
    x: float
    y: float
    z_min: float = 0.0
    z_max: float = 60.0
    shape: ObstacleShape = ObstacleShape.CIRCLE
    radius: float = 25.0
    width: float = 40.0
    height: float = 40.0
    safety_buffer: float = 15.0
    is_dynamic: bool = False
    vx: float = 0.0
    vy: float = 0.0

    @property
    def effective_radius(self) -> float:
        """Radius including safety boundary buffer."""
        return self.radius + self.safety_buffer

    def step(self, dt: float, world_width: float = 1000.0, world_height: float = 1000.0) -> None:
        """Updates position of moving dynamic obstacles."""
        if not self.is_dynamic:
            return
        self.x += self.vx * dt
        self.y += self.vy * dt
        # Bounce off boundaries
        if self.x < 50.0 or self.x > world_width - 50.0:
            self.vx = -self.vx
        if self.y < 50.0 or self.y > world_height - 50.0:
            self.vy = -self.vy

    def contains_point(self, px: float, py: float, pz: float = 30.0, with_buffer: bool = True) -> bool:
        """Checks if a 3D coordinate falls inside the obstacle volume."""
        if pz < self.z_min or pz > self.z_max:
            return False

        buf = self.safety_buffer if with_buffer else 0.0

        if self.shape == ObstacleShape.CIRCLE:
            dist = math.sqrt((px - self.x) ** 2 + (py - self.y) ** 2)
            return dist <= (self.radius + buf)
        else:
            half_w = (self.width / 2.0) + buf
            half_h = (self.height / 2.0) + buf
            return (self.x - half_w <= px <= self.x + half_w) and (self.y - half_h <= py <= self.y + half_h)

    def intersects_segment(
        self,
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        altitude: float = 30.0,
        with_buffer: bool = True,
    ) -> bool:
        """
        Calculates whether a 2D line segment between p1 and p2 intersects
        the obstacle's cylindrical volume at given altitude.
        """
        if altitude < self.z_min or altitude > self.z_max:
            return False

        r = (self.radius + self.safety_buffer) if with_buffer else self.radius

        x1, y1 = p1
        x2, y2 = p2
        cx, cy = self.x, self.y

        # Vector from p1 to p2
        dx = x2 - x1
        dy = y2 - y1
        seg_len_sq = dx * dx + dy * dy

        if seg_len_sq < 1e-6:
            return math.sqrt((x1 - cx) ** 2 + (y1 - cy) ** 2) <= r

        # Project center point onto segment
        t = max(0.0, min(1.0, ((cx - x1) * dx + (cy - y1) * dy) / seg_len_sq))
        proj_x = x1 + t * dx
        proj_y = y1 + t * dy

        dist_sq = (proj_x - cx) ** 2 + (proj_y - cy) ** 2
        return dist_sq <= (r * r)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "z_min": self.z_min,
            "z_max": self.z_max,
            "shape": self.shape.value,
            "radius": round(self.radius, 1),
            "effective_radius": round(self.effective_radius, 1),
            "width": round(self.width, 1),
            "height": round(self.height, 1),
            "safety_buffer": self.safety_buffer,
            "is_dynamic": self.is_dynamic,
            "vx": round(self.vx, 2),
            "vy": round(self.vy, 2),
        }
