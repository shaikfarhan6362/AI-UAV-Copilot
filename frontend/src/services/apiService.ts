/**
 * API Service for AI UAV Copilot Ground System.
 */

const BASE_URL = "";

export const apiService = {
  async getStatus() {
    const res = await fetch(`${BASE_URL}/api/status`);
    return res.json();
  },

  async startSimulation(altitude: number = 35.0) {
    const res = await fetch(`${BASE_URL}/api/simulation/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ altitude }),
    });
    return res.json();
  },

  async pauseSimulation() {
    const res = await fetch(`${BASE_URL}/api/simulation/pause`, { method: "POST" });
    return res.json();
  },

  async resumeSimulation() {
    const res = await fetch(`${BASE_URL}/api/simulation/resume`, { method: "POST" });
    return res.json();
  },

  async resetSimulation() {
    const res = await fetch(`${BASE_URL}/api/simulation/reset`, { method: "POST" });
    return res.json();
  },

  async setSpeedMultiplier(multiplier: number) {
    const res = await fetch(`${BASE_URL}/api/simulation/speed`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ multiplier }),
    });
    return res.json();
  },

  async emergencyStop() {
    const res = await fetch(`${BASE_URL}/api/simulation/emergency-stop`, { method: "POST" });
    return res.json();
  },

  async getTelemetryHistory(count: number = 100) {
    const res = await fetch(`${BASE_URL}/api/telemetry/history?count=${count}`);
    return res.json();
  },

  async listScenarios() {
    const res = await fetch(`${BASE_URL}/api/scenarios`);
    return res.json();
  },

  async loadScenario(scenarioId: string) {
    const res = await fetch(`${BASE_URL}/api/scenarios/load`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_id: scenarioId }),
    });
    return res.json();
  },

  async injectFailure(failureType: string) {
    const res = await fetch(`${BASE_URL}/api/failures/inject`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ failure_type: failureType }),
    });
    return res.json();
  },

  async clearFailure(failureType: string) {
    const res = await fetch(`${BASE_URL}/api/failures/clear`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ failure_type: failureType }),
    });
    return res.json();
  },

  async clearAllFailures() {
    const res = await fetch(`${BASE_URL}/api/failures/clear-all`, { method: "POST" });
    return res.json();
  },

  async addDynamicObstacle(x: number, y: number, radius: number = 25.0) {
    const res = await fetch(`${BASE_URL}/api/obstacles/add`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ x, y, radius }),
    });
    return res.json();
  },

  async clearDynamicObstacles() {
    const res = await fetch(`${BASE_URL}/api/obstacles/clear`, { method: "POST" });
    return res.json();
  },

  async listMissions() {
    const res = await fetch(`${BASE_URL}/api/missions`);
    return res.json();
  },

  async triggerRTH() {
    const res = await fetch(`${BASE_URL}/api/missions/rth`, { method: "POST" });
    return res.json();
  },

  async createMission(missionData: {
    name: string;
    start_pos: [number, number];
    destination: [number, number];
    intermediate_waypoints: [number, number][];
    target_altitude_m: number;
  }) {
    const res = await fetch(`${BASE_URL}/api/missions/create`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(missionData),
    });
    return res.json();
  },
};
