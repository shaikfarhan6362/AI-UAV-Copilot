import React, { useState, useEffect } from "react";
import { TelemetryPacket } from "../types/telemetry";
import { wsService } from "../services/websocketService";
import { apiService } from "../services/apiService";
import { FlightOverview } from "../components/FlightOverview";
import { TelemetryDisplay } from "../components/TelemetryDisplay";
import { FlightControls } from "../components/FlightControls";
import { ScenarioSelector } from "../components/ScenarioSelector";
import { AICopilotPanel } from "../components/AICopilotPanel";
import { TacticalMap } from "../map/TacticalMap";
import { TelemetryCharts } from "../charts/TelemetryCharts";

export const Dashboard: React.FC = () => {
  const [telemetry, setTelemetry] = useState<TelemetryPacket | null>(null);
  const [historyPoints, setHistoryPoints] = useState<any[]>([]);
  const [isConnected, setIsConnected] = useState<boolean>(false);
  const [speedMultiplier, setSpeedMultiplier] = useState<number>(1.0);

  useEffect(() => {
    // Connect WebSocket
    wsService.connect();

    const unsubTele = wsService.onTelemetry((packet) => {
      setTelemetry(packet);
      setHistoryPoints((prev) => [
        ...prev.slice(-60),
        {
          time: packet.timestamp,
          alt: packet.drone.z,
          bat: packet.drone.battery_percentage,
          spd: packet.drone.horizontal_speed,
          vz: packet.drone.vz,
        },
      ]);
    });

    const unsubConn = wsService.onConnectionChange((connected) => {
      setIsConnected(connected);
    });

    // Initial status fetch
    apiService.getStatus().then((st) => {
      if (st.speed_multiplier) setSpeedMultiplier(st.speed_multiplier);
    });

    return () => {
      unsubTele();
      unsubConn();
      wsService.disconnect();
    };
  }, []);

  const handleRefresh = async () => {
    const st = await apiService.getStatus();
    if (st.speed_multiplier) setSpeedMultiplier(st.speed_multiplier);
  };

  const handleMapClick = async (x: number, y: number) => {
    // Add dynamic obstacle at clicked coordinates
    await apiService.addDynamicObstacle(x, y, 25.0);
    handleRefresh();
  };

  if (!telemetry) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col items-center justify-center font-mono">
        <div className="w-8 h-8 border-2 border-cyan-400 border-t-transparent rounded-full animate-spin mb-4" />
        <p className="text-cyan-400 text-sm tracking-wider uppercase">
          Initializing AI UAV Copilot GCS Link...
        </p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#070b13] text-slate-100 flex flex-col p-3 md:p-6 font-sans">
      {/* Header Bar */}
      <header className="flex justify-between items-center mb-4 pb-3 border-b border-slate-800">
        <div className="flex items-center gap-3">
          <div className="w-3 h-3 rounded-full bg-cyan-400 animate-pulse shadow-lg shadow-cyan-400/50" />
          <h1 className="text-lg md:text-xl font-bold tracking-wider font-mono text-cyan-400">
            AI UAV COPILOT // AUTONOMOUS GROUND STATION
          </h1>
        </div>
        <div className="flex items-center gap-4 text-xs font-mono">
          <span className="text-slate-400">
            WS LINK:{" "}
            <span className={isConnected ? "text-emerald-400 font-bold" : "text-red-400 font-bold"}>
              {isConnected ? "ONLINE (10Hz)" : "OFFLINE"}
            </span>
          </span>
          <span className="text-slate-500 hidden sm:inline">
            UTC: {new Date(telemetry.timestamp * 1000).toISOString().substr(11, 8)}
          </span>
        </div>
      </header>

      {/* Top Banner: Flight Overview */}
      <section className="mb-4">
        <FlightOverview
          drone={telemetry.drone}
          missionStatus={telemetry.navigation.is_mission_complete ? "COMPLETED" : telemetry.navigation.is_mission_active ? "EN ROUTE" : "IDLE"}
          assessment={telemetry.copilot.assessment}
        />
      </section>

      {/* Main Grid: Live Map + AI Copilot + Avionics */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 mb-4">
        {/* Tactical Airspace Map (5 cols) */}
        <div className="lg:col-span-5">
          <TacticalMap
            drone={telemetry.drone}
            navigation={telemetry.navigation}
            onMapClick={handleMapClick}
          />
        </div>

        {/* AI Copilot Decision Engine (4 cols) */}
        <div className="lg:col-span-4">
          <AICopilotPanel
            copilot={telemetry.copilot}
            anomaly={telemetry.anomaly}
          />
        </div>

        {/* Avionics & Subsystem Telemetry (3 cols) */}
        <div className="lg:col-span-3">
          <TelemetryDisplay
            drone={telemetry.drone}
            metrics={telemetry.derived_metrics}
          />
        </div>
      </div>

      {/* Middle Section: Real-Time Telemetry Analytics Charts */}
      <section className="mb-4">
        <TelemetryCharts dataPoints={historyPoints} />
      </section>

      {/* Bottom Section: Flight Controls & Scenarios */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <FlightControls
          flightMode={telemetry.drone.flight_mode}
          speedMultiplier={speedMultiplier}
          onRefresh={handleRefresh}
        />
        <ScenarioSelector
          activeFailures={telemetry.drone.active_failures}
          onRefresh={handleRefresh}
        />
      </div>
    </div>
  );
};
