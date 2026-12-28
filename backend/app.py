"""
AI UAV Copilot - Main Application Server.
Hosts async simulation tick loop (10 Hz), REST API endpoints,
WebSocket real-time telemetry streaming, and the static frontend dashboard.
"""

import asyncio
import json
import logging
import os
import time
from typing import Dict, Any
from aiohttp import web, WSMsgType

from config.simulation_config import SIM_CONFIG
from backend.simulation.drone_simulator import DroneSimulator
from backend.navigation.route_manager import RouteManager
from backend.telemetry.telemetry_processor import TelemetryProcessor
from backend.telemetry.telemetry_streamer import WebSocketStreamer
from backend.ai.anomaly_evaluator import HybridAnomalyEvaluator
from backend.copilot.copilot_engine import AICopilotEngine
from backend.missions.mission_manager import MissionManager
from backend.scenarios.scenario_manager import ScenarioManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("uav_copilot")


class UAVCopilotApp:
    def __init__(self):
        # Core subsystems
        self.simulator = DroneSimulator(
            initial_x=SIM_CONFIG.default_home_x,
            initial_y=SIM_CONFIG.default_home_y,
            initial_z=SIM_CONFIG.default_home_z,
        )
        self.route_manager = RouteManager(world_width=1000.0, world_height=1000.0)
        self.telemetry_processor = TelemetryProcessor()
        self.anomaly_evaluator = HybridAnomalyEvaluator()
        self.copilot_engine = AICopilotEngine(autonomous_intervention=True)
        self.mission_manager = MissionManager()
        self.scenario_manager = ScenarioManager(self.simulator, self.route_manager, self.mission_manager)
        self.streamer = WebSocketStreamer()

        # Background simulation loop task
        self.sim_task: Optional[asyncio.Task] = None
        self.is_running = True

        # Initialize default mission
        self._setup_initial_mission()

    def _setup_initial_mission(self) -> None:
        if self.mission_manager.active_mission:
            m = self.mission_manager.active_mission
            self.route_manager.set_mission(
                start_pos=m.start_pos,
                destination=m.destination,
                intermediate_waypoints=m.intermediate_waypoints,
                altitude=m.target_altitude_m,
            )

    async def simulation_loop(self) -> None:
        """Fixed-rate 10 Hz simulation and telemetry broadcast loop."""
        tick_interval = SIM_CONFIG.dt_seconds  # 0.1s
        logger.info(f"Simulation loop started at {SIM_CONFIG.tick_rate_hz} Hz (dt={tick_interval}s)")

        while self.is_running:
            t0 = time.time()
            try:
                # 1. Step drone dynamics & physics
                self.simulator.step(dt=tick_interval)

                # 2. Update navigation (waypoint target, collision checking, dynamic rerouting)
                nav_event = self.route_manager.update(self.simulator.state, dt=tick_interval)
                nav_summary = self.route_manager.get_navigation_summary()

                # If mission just completed, trigger stats compilation
                if nav_event and nav_event.get("event") == "MISSION_COMPLETE":
                    self.mission_manager.complete_active_mission(
                        self.simulator.state.to_dict(),
                        reroute_count=len(self.route_manager.reroute_history),
                    )

                # 3. Anomaly Detection & Safety Engine
                drone_dict = self.simulator.state.to_dict()
                anomaly_report = self.anomaly_evaluator.evaluate(drone_dict)

                # 4. AI Copilot Decision Engine
                # Get latest derived metrics from telemetry history for range calculation
                latest_packet = self.telemetry_processor.history[-1] if self.telemetry_processor.history else None
                derived_metrics = latest_packet.derived_metrics if latest_packet else {}

                copilot_summary = self.copilot_engine.evaluate(
                    self.simulator.state,
                    nav_summary,
                    anomaly_report,
                    self.route_manager,
                    derived_metrics,
                )

                # 5. Process Telemetry & Store in History Buffer
                packet = self.telemetry_processor.process_and_store(
                    self.simulator.state,
                    nav_summary,
                    copilot_summary,
                    anomaly_report,
                )

                # 6. Broadcast over WebSockets to all connected dashboard clients
                if self.streamer.client_count > 0:
                    await self.streamer.broadcast(packet.to_dict())

            except Exception as e:
                logger.error(f"Error in simulation tick: {e}", exc_info=True)

            elapsed = time.time() - t0
            sleep_time = max(0.005, tick_interval - elapsed)
            await asyncio.sleep(sleep_time)


# Route Handlers
async def get_status(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    return web.json_response({
        "status": "OPERATIONAL",
        "system": "AI UAV Copilot Ground System",
        "simulation_running": not app_state.simulator.is_paused,
        "speed_multiplier": app_state.simulator.speed_multiplier,
        "connected_ws_clients": app_state.streamer.client_count,
        "active_failures": list(app_state.simulator.state.active_failures),
        "flight_mode": app_state.simulator.state.flight_mode.value,
        "assessment": app_state.copilot_engine.current_assessment,
    })


async def sim_start(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    body = await request.json() if request.can_read_body else {}
    target_alt = float(body.get("altitude", 35.0))
    success = app_state.simulator.arm_and_takeoff(target_alt)
    app_state.mission_manager.start_active_mission(initial_battery=app_state.simulator.state.battery_percentage)
    return web.json_response({"success": success, "flight_mode": app_state.simulator.state.flight_mode.value})


async def sim_pause(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    app_state.simulator.pause()
    return web.json_response({"success": True, "paused": True})


async def sim_resume(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    app_state.simulator.resume()
    return web.json_response({"success": True, "paused": False})


async def sim_reset(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    app_state.simulator.reset()
    app_state.route_manager.clear_dynamic_obstacles()
    app_state._setup_initial_mission()
    app_state.telemetry_processor.clear()
    app_state.copilot_engine.active_recommendations.clear()
    app_state.copilot_engine.current_assessment = "NOMINAL"
    return web.json_response({"success": True, "message": "Simulation reset to initial state."})


async def sim_speed(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    body = await request.json()
    multiplier = float(body.get("multiplier", 1.0))
    app_state.simulator.set_speed_multiplier(multiplier)
    return web.json_response({"success": True, "multiplier": app_state.simulator.speed_multiplier})


async def sim_emergency_stop(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    app_state.simulator.emergency_stop()
    return web.json_response({"success": True, "flight_mode": app_state.simulator.state.flight_mode.value})


async def get_latest_telemetry(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    history = app_state.telemetry_processor.get_recent_history(1)
    if history:
        return web.json_response(history[-1])
    return web.json_response({"error": "No telemetry available yet"}, status=404)


async def get_telemetry_history(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    count = int(request.query.get("count", 100))
    history = app_state.telemetry_processor.get_recent_history(count)
    return web.json_response({"count": len(history), "packets": history})


async def list_missions(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    missions = app_state.mission_manager.list_missions()
    active = app_state.mission_manager.active_mission.to_dict() if app_state.mission_manager.active_mission else None
    return web.json_response({
        "missions": missions,
        "active_mission": active,
        "completed_stats": app_state.mission_manager.completed_mission_stats,
    })


async def create_mission(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    body = await request.json()
    name = body.get("name", "Custom Mission")
    start = tuple(body.get("start_pos", [50.0, 50.0]))
    dest = tuple(body.get("destination", [800.0, 800.0]))
    wps = [tuple(w) for w in body.get("intermediate_waypoints", [])]
    alt = float(body.get("target_altitude_m", 35.0))

    mission = app_state.mission_manager.create_custom_mission(name, start, dest, wps, alt)
    app_state.route_manager.set_mission(start, dest, wps, alt)
    return web.json_response({"success": True, "mission": mission.to_dict()})


async def trigger_rth(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    success = app_state.route_manager.initiate_return_to_home(app_state.simulator.state)
    return web.json_response({"success": success, "flight_mode": app_state.simulator.state.flight_mode.value})


async def list_scenarios(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    scenarios = app_state.scenario_manager.get_available_scenarios()
    return web.json_response({
        "active_scenario": app_state.scenario_manager.active_scenario_name,
        "scenarios": scenarios,
    })


async def load_scenario(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    body = await request.json()
    scenario_id = body.get("scenario_id")
    if not scenario_id:
        return web.json_response({"error": "scenario_id required"}, status=400)
    result = app_state.scenario_manager.load_scenario(scenario_id)
    return web.json_response({"success": True, "result": result})


async def inject_failure(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    body = await request.json()
    failure_type = body.get("failure_type")
    if not failure_type:
        return web.json_response({"error": "failure_type required"}, status=400)
    app_state.simulator.inject_failure(failure_type)
    return web.json_response({"success": True, "active_failures": list(app_state.simulator.state.active_failures)})


async def clear_failure(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    body = await request.json()
    failure_type = body.get("failure_type")
    if not failure_type:
        return web.json_response({"error": "failure_type required"}, status=400)
    cleared = app_state.simulator.clear_failure(failure_type)
    return web.json_response({"success": cleared, "active_failures": list(app_state.simulator.state.active_failures)})


async def clear_all_failures(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    app_state.simulator.clear_all_failures()
    return web.json_response({"success": True, "active_failures": []})


async def add_dynamic_obstacle(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    body = await request.json()
    x = float(body.get("x", 200.0))
    y = float(body.get("y", 200.0))
    radius = float(body.get("radius", 25.0))
    obs = app_state.route_manager.add_dynamic_obstacle(x, y, radius)
    return web.json_response({"success": True, "obstacle": obs.to_dict()})


async def clear_dynamic_obstacles(request: web.Request) -> web.Response:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    app_state.route_manager.clear_dynamic_obstacles()
    return web.json_response({"success": True, "obstacle_count": len(app_state.route_manager.obstacles)})


async def websocket_handler(request: web.Request) -> web.WebSocketResponse:
    app_state: UAVCopilotApp = request.app["copilot_app"]
    ws = web.WebSocketResponse(heartbeat=15.0)
    await ws.prepare(request)
    await app_state.streamer.register(ws)

    # Send immediate latest packet upon connection
    latest = app_state.telemetry_processor.get_recent_history(1)
    if latest:
        await ws.send_str(json.dumps(latest[-1]))

    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                # Client can send commands via WebSocket as well
                try:
                    data = json.loads(msg.data)
                    cmd = data.get("command")
                    if cmd == "PING":
                        await ws.send_str(json.dumps({"type": "PONG", "timestamp": time.time()}))
                except Exception:
                    pass
            elif msg.type == WSMsgType.ERROR:
                logger.warning(f"WebSocket connection closed with error {ws.exception()}")
    finally:
        await app_state.streamer.unregister(ws)

    return ws


async def index_handler(request: web.Request) -> web.Response:
    static_index = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if os.path.exists(static_index):
        return web.FileResponse(static_index)
    return web.Response(text="AI UAV Copilot Ground System Backend Ready", content_type="text/plain")


async def init_app() -> web.Application:
    app = web.Application()
    copilot_app = UAVCopilotApp()
    app["copilot_app"] = copilot_app

    # Startup & Cleanup hooks for simulation loop
    async def on_startup(app: web.Application):
        copilot_app.sim_task = asyncio.create_task(copilot_app.simulation_loop())

    async def on_cleanup(app: web.Application):
        copilot_app.is_running = False
        if copilot_app.sim_task:
            copilot_app.sim_task.cancel()
            try:
                await copilot_app.sim_task
            except asyncio.CancelledError:
                pass

    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)

    # Register Routes
    app.router.add_get("/", index_handler)
    app.router.add_get("/api/status", get_status)
    app.router.add_post("/api/simulation/start", sim_start)
    app.router.add_post("/api/simulation/pause", sim_pause)
    app.router.add_post("/api/simulation/resume", sim_resume)
    app.router.add_post("/api/simulation/reset", sim_reset)
    app.router.add_post("/api/simulation/speed", sim_speed)
    app.router.add_post("/api/simulation/emergency-stop", sim_emergency_stop)

    app.router.add_get("/api/telemetry/latest", get_latest_telemetry)
    app.router.add_get("/api/telemetry/history", get_telemetry_history)

    app.router.add_get("/api/missions", list_missions)
    app.router.add_post("/api/missions/create", create_mission)
    app.router.add_post("/api/missions/rth", trigger_rth)

    app.router.add_get("/api/scenarios", list_scenarios)
    app.router.add_post("/api/scenarios/load", load_scenario)

    app.router.add_post("/api/failures/inject", inject_failure)
    app.router.add_post("/api/failures/clear", clear_failure)
    app.router.add_post("/api/failures/clear-all", clear_all_failures)

    app.router.add_post("/api/obstacles/add", add_dynamic_obstacle)
    app.router.add_post("/api/obstacles/clear", clear_dynamic_obstacles)

    app.router.add_get("/ws/telemetry", websocket_handler)

    static_dir = os.path.join(os.path.dirname(__file__), "static")
    if os.path.exists(static_dir):
        app.router.add_static("/static/", static_dir)

    return app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    web.run_app(init_app(), host="0.0.0.0", port=port)
