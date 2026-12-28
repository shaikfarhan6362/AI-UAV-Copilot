"""
Async WebSocket Telemetry Streamer.
Maintains active real-time client WebSocket connections and broadcasts telemetry packets.
"""

import json
import logging
from typing import Set, Any, Dict
from aiohttp import web

logger = logging.getLogger(__name__)


class WebSocketStreamer:
    def __init__(self):
        self.active_connections: Set[web.WebSocketResponse] = set()

    async def register(self, ws: web.WebSocketResponse) -> None:
        self.active_connections.add(ws)
        logger.info(f"WebSocket client connected. Total clients: {len(self.active_connections)}")

    async def unregister(self, ws: web.WebSocketResponse) -> None:
        if ws in self.active_connections:
            self.active_connections.remove(ws)
            logger.info(f"WebSocket client disconnected. Total clients: {len(self.active_connections)}")

    async def broadcast(self, data: Dict[str, Any]) -> None:
        """Broadcasts data payload to all connected clients."""
        if not self.active_connections:
            return

        payload_str = json.dumps(data)
        stale_connections = []

        for ws in self.active_connections:
            if ws.closed:
                stale_connections.append(ws)
                continue
            try:
                await ws.send_str(payload_str)
            except Exception as e:
                logger.warning(f"Error broadcasting to client: {e}")
                stale_connections.append(ws)

        for ws in stale_connections:
            if ws in self.active_connections:
                self.active_connections.remove(ws)

    @property
    def client_count(self) -> int:
        return len(self.active_connections)
