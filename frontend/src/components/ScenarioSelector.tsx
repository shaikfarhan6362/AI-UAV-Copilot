import React from "react";
import { apiService } from "../services/apiService";

interface Props {
  activeFailures: string[];
  onRefresh: () => void;
}

export const ScenarioSelector: React.FC<Props> = ({ activeFailures, onRefresh }) => {
  const scenarios = [
    { id: "NORMAL_FLIGHT", name: "1. Normal Flight", color: "hover:border-emerald-500" },
    { id: "LOW_BATTERY", name: "2. Low Battery & RTH", color: "hover:border-amber-500" },
    { id: "GPS_FAILURE", name: "3. GPS Failure", color: "hover:border-red-500" },
    { id: "ALTITUDE_ANOMALY", name: "4. Altitude Sink Rate", color: "hover:border-red-500" },
    { id: "OBSTACLE_DETECTION", name: "5. Obstacle Rerouting", color: "hover:border-cyan-500" },
    { id: "HIGH_WIND", name: "6. High Crosswind", color: "hover:border-amber-500" },
    { id: "COMMUNICATION_LOSS", name: "7. Comms Loss Failsafe", color: "hover:border-purple-500" },
    { id: "MULTIPLE_SIMULTANEOUS_FAILURES", name: "8. Compound Stress Test", color: "hover:border-red-500" },
  ];

  const handleLoadScenario = async (id: string) => {
    await apiService.loadScenario(id);
    onRefresh();
  };

  const handleToggleFailure = async (ft: string) => {
    if (activeFailures.includes(ft)) {
      await apiService.clearFailure(ft);
    } else {
      await apiService.injectFailure(ft);
    }
    onRefresh();
  };

  const handleAddDynamicObstacle = async () => {
    // Add obstacle midway in airspace
    await apiService.addDynamicObstacle(200 + Math.random() * 300, 200 + Math.random() * 300, 25.0);
    onRefresh();
  };

  const handleClearDynamicObstacles = async () => {
    await apiService.clearDynamicObstacles();
    onRefresh();
  };

  return (
    <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-4 backdrop-blur-md">
      <h2 className="text-sm font-semibold tracking-wider text-cyan-400 uppercase mb-3 border-b border-slate-800 pb-2">
        Operational Scenarios & Fault Injections
      </h2>

      {/* Preset Scenarios */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-3">
        {scenarios.map((sc) => (
          <button
            key={sc.id}
            onClick={() => handleLoadScenario(sc.id)}
            className={`bg-slate-950/80 text-slate-300 font-mono text-[11px] p-2 rounded border border-slate-800 transition text-left ${sc.color} hover:bg-slate-800`}
          >
            {sc.name}
          </button>
        ))}
      </div>

      {/* Interactive Fault Toggles */}
      <div className="pt-2 border-t border-slate-800/80 flex flex-wrap gap-1.5 items-center">
        <span className="text-[11px] text-slate-400 font-mono mr-1">QUICK INJECT:</span>

        {[
          { key: "LOW_BATTERY", label: "⚡ Bat Drop" },
          { key: "GPS_FAILURE", label: "🛰 GPS Loss" },
          { key: "ALTITUDE_ANOMALY", label: "📉 Sink Drop" },
          { key: "HIGH_WIND", label: "💨 16m/s Wind" },
          { key: "COMM_LOSS", label: "📡 Comms Cut" },
        ].map((f) => {
          const isActive = activeFailures.includes(f.key);
          return (
            <button
              key={f.key}
              onClick={() => handleToggleFailure(f.key)}
              className={`px-2 py-1 rounded text-[10px] font-mono font-bold border transition ${
                isActive
                  ? "bg-red-900/60 border-red-500 text-red-200 animate-pulse"
                  : "bg-slate-800 border-slate-700 text-slate-300 hover:border-slate-500"
              }`}
            >
              {f.label}
            </button>
          );
        })}

        <button
          onClick={handleAddDynamicObstacle}
          className="px-2 py-1 rounded text-[10px] font-mono font-bold border bg-cyan-950/60 border-cyan-600 text-cyan-200 hover:bg-cyan-900"
        >
          + Dynamic Obstacle
        </button>

        <button
          onClick={handleClearDynamicObstacles}
          className="px-2 py-1 rounded text-[10px] font-mono text-slate-400 hover:text-slate-200"
        >
          Clear Obstacles
        </button>
      </div>
    </div>
  );
};
