"""
Integration tests for Backend REST APIs and Flight Scenarios.
"""

import pytest
from aiohttp.test_utils import AioHTTPTestCase, unittest_run_loop
from aiohttp import web
from backend.app import init_app


class TestUAVCopilotAPI(AioHTTPTestCase):
    async def get_application(self):
        return await init_app()

    @unittest_run_loop
    async def test_get_status(self):
        resp = await self.client.request("GET", "/api/status")
        assert resp.status == 200
        data = await resp.json()
        assert data["status"] == "OPERATIONAL"
        assert "simulation_running" in data
        assert "flight_mode" in data

    @unittest_run_loop
    async def test_list_and_load_scenarios(self):
        # 1. List scenarios
        resp = await self.client.request("GET", "/api/scenarios")
        assert resp.status == 200
        data = await resp.json()
        assert len(data["scenarios"]) == 8

        # 2. Load Scenario 2: LOW_BATTERY
        resp_load = await self.client.request("POST", "/api/scenarios/load", json={"scenario_id": "LOW_BATTERY"})
        assert resp_load.status == 200
        load_data = await resp_load.json()
        assert load_data["success"] is True
        assert "LOW_BATTERY" in load_data["result"]["active_failures"]

        # 3. Load Scenario 5: OBSTACLE_DETECTION
        resp_obs = await self.client.request("POST", "/api/scenarios/load", json={"scenario_id": "OBSTACLE_DETECTION"})
        assert resp_obs.status == 200
        obs_data = await resp_obs.json()
        assert obs_data["success"] is True
        assert obs_data["result"]["obstacle_count"] >= 5

    @unittest_run_loop
    async def test_simulation_controls(self):
        # Start
        resp_start = await self.client.request("POST", "/api/simulation/start", json={"altitude": 30.0})
        assert resp_start.status == 200
        data = await resp_start.json()
        assert data["success"] is True
        assert data["flight_mode"] == "TAKEOFF"

        # Pause
        resp_pause = await self.client.request("POST", "/api/simulation/pause")
        assert resp_pause.status == 200
        assert (await resp_pause.json())["paused"] is True

        # Speed
        resp_spd = await self.client.request("POST", "/api/simulation/speed", json={"multiplier": 2.5})
        assert resp_spd.status == 200
        assert (await resp_spd.json())["multiplier"] == 2.5

        # Reset
        resp_reset = await self.client.request("POST", "/api/simulation/reset")
        assert resp_reset.status == 200

    @unittest_run_loop
    async def test_failures_injection_api(self):
        # Inject GPS Failure
        resp = await self.client.request("POST", "/api/failures/inject", json={"failure_type": "GPS_FAILURE"})
        assert resp.status == 200
        data = await resp.json()
        assert "GPS_FAILURE" in data["active_failures"]

        # Clear GPS Failure
        resp_clr = await self.client.request("POST", "/api/failures/clear", json={"failure_type": "GPS_FAILURE"})
        assert resp_clr.status == 200
        data_clr = await resp_clr.json()
        assert "GPS_FAILURE" not in data_clr["active_failures"]

    @unittest_run_loop
    async def test_obstacle_api(self):
        # Add dynamic obstacle
        resp = await self.client.request("POST", "/api/obstacles/add", json={"x": 220.0, "y": 220.0, "radius": 35.0})
        assert resp.status == 200
        data = await resp.json()
        assert data["success"] is True
        assert data["obstacle"]["x"] == 220.0
        assert data["obstacle"]["radius"] == 35.0

        # Clear
        resp_clear = await self.client.request("POST", "/api/obstacles/clear")
        assert resp_clear.status == 200

    @unittest_run_loop
    async def test_mission_api(self):
        resp = await self.client.request("GET", "/api/missions")
        assert resp.status == 200
        data = await resp.json()
        assert len(data["missions"]) >= 3
        assert data["active_mission"] is not None

        # Create custom mission
        resp_create = await self.client.request("POST", "/api/missions/create", json={
            "name": "Custom Test Grid",
            "start_pos": [100.0, 100.0],
            "destination": [850.0, 850.0],
            "intermediate_waypoints": [[400.0, 300.0]],
            "target_altitude_m": 45.0,
        })
        assert resp_create.status == 200
        assert (await resp_create.json())["success"] is True
