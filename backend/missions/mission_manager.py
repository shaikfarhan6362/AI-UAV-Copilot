"""
UAV Mission Manager.
Manages mission lifecycle, waypoint sequences, survey corridors,
and post-flight statistical debrief reports.
"""

from typing import Dict, Any, List, Tuple, Optional
import time
import math


class MissionStatus:
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    ABORTED = "ABORTED"


class Mission:
    def __init__(
        self,
        mission_id: str,
        name: str,
        description: str,
        start_pos: Tuple[float, float],
        destination: Tuple[float, float],
        intermediate_waypoints: Optional[List[Tuple[float, float]]] = None,
        target_altitude_m: float = 35.0,
    ):
        self.mission_id = mission_id
        self.name = name
        self.description = description
        self.start_pos = start_pos
        self.destination = destination
        self.intermediate_waypoints = intermediate_waypoints or []
        self.target_altitude_m = target_altitude_m
        self.status = MissionStatus.PENDING
        self.created_at = time.time()
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        self.initial_battery_pct: float = 100.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mission_id": self.mission_id,
            "name": self.name,
            "description": self.description,
            "start_pos": list(self.start_pos),
            "destination": list(self.destination),
            "intermediate_waypoints": [list(w) for w in self.intermediate_waypoints],
            "target_altitude_m": self.target_altitude_m,
            "status": self.status,
            "created_at": round(self.created_at, 1),
        }


class MissionManager:
    def __init__(self):
        self.missions: Dict[str, Mission] = {}
        self.active_mission: Optional[Mission] = None
        self.completed_mission_stats: Optional[Dict[str, Any]] = None
        self._init_preset_missions()

    def _init_preset_missions(self) -> None:
        """Pre-seeds standard UAV operational flight missions."""
        m1 = Mission(
            mission_id="mission-recon",
            name="Alpha Sector Reconnaissance",
            description="Perimeter surveillance corridor covering north-east tactical sector.",
            start_pos=(50.0, 50.0),
            destination=(800.0, 800.0),
            intermediate_waypoints=[(300.0, 150.0), (600.0, 450.0), (850.0, 500.0)],
            target_altitude_m=35.0,
        )

        m2 = Mission(
            mission_id="mission-infrastructure",
            name="Critical Infrastructure Survey",
            description="Inspection of utility towers and facility perimeter avoiding radar obstacles.",
            start_pos=(50.0, 50.0),
            destination=(750.0, 200.0),
            intermediate_waypoints=[(150.0, 500.0), (550.0, 750.0), (750.0, 550.0)],
            target_altitude_m=40.0,
        )

        m3 = Mission(
            mission_id="mission-transit",
            name="Cross-Airspace Transit",
            description="Direct point-to-point transit across the full test airspace.",
            start_pos=(50.0, 50.0),
            destination=(900.0, 900.0),
            intermediate_waypoints=[(500.0, 500.0)],
            target_altitude_m=45.0,
        )

        self.missions[m1.mission_id] = m1
        self.missions[m2.mission_id] = m2
        self.missions[m3.mission_id] = m3
        self.active_mission = m1

    def create_custom_mission(
        self,
        name: str,
        start_pos: Tuple[float, float],
        destination: Tuple[float, float],
        intermediate_waypoints: Optional[List[Tuple[float, float]]] = None,
        altitude: float = 35.0,
        description: str = "Custom Operator Mission",
    ) -> Mission:
        """Creates a custom mission with user-specified coordinates."""
        mid = f"mission-custom-{int(time.time())}"
        mission = Mission(
            mission_id=mid,
            name=name,
            description=description,
            start_pos=start_pos,
            destination=destination,
            intermediate_waypoints=intermediate_waypoints,
            target_altitude_m=altitude,
        )
        self.missions[mid] = mission
        self.active_mission = mission
        return mission

    def start_active_mission(self, initial_battery: float = 100.0) -> Optional[Mission]:
        if self.active_mission:
            self.active_mission.status = MissionStatus.IN_PROGRESS
            self.active_mission.start_time = time.time()
            self.active_mission.initial_battery_pct = initial_battery
            return self.active_mission
        return None

    def complete_active_mission(self, drone_data: Dict[str, Any], reroute_count: int = 0) -> Dict[str, Any]:
        """Calculates final mission statistics upon arrival."""
        if not self.active_mission:
            return {}

        self.active_mission.status = MissionStatus.COMPLETED
        self.active_mission.end_time = time.time()
        elapsed_time = round(
            (self.active_mission.end_time - (self.active_mission.start_time or self.active_mission.created_at)), 1
        )
        dist = drone_data.get("total_distance_traveled_m", 0.0)
        bat_used = max(0.0, self.active_mission.initial_battery_pct - drone_data.get("battery_percentage", 100.0))

        stats = {
            "mission_id": self.active_mission.mission_id,
            "mission_name": self.active_mission.name,
            "status": "COMPLETED",
            "flight_duration_s": elapsed_time,
            "total_distance_m": round(dist, 1),
            "average_speed_ms": round(dist / max(1.0, elapsed_time), 2),
            "battery_consumed_pct": round(bat_used, 1),
            "reroute_count": reroute_count,
            "completion_timestamp": time.time(),
        }
        self.completed_mission_stats = stats
        return stats

    def list_missions(self) -> List[Dict[str, Any]]:
        return [m.to_dict() for m in self.missions.values()]
