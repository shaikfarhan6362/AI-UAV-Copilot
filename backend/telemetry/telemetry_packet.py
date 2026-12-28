"""
Telemetry Packet Schema.
Standardized telemetry data structure transmitted across internal pipelines
and broadcast to external ground control stations.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
import time


@dataclass
class TelemetryPacket:
    sequence_id: int
    timestamp: float
    drone: Dict[str, Any]
    navigation: Dict[str, Any]
    copilot: Dict[str, Any]
    anomaly: Dict[str, Any]
    derived_metrics: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sequence_id": self.sequence_id,
            "timestamp": self.timestamp,
            "drone": self.drone,
            "navigation": self.navigation,
            "copilot": self.copilot,
            "anomaly": self.anomaly,
            "derived_metrics": self.derived_metrics,
        }
