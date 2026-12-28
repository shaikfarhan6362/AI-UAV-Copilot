import React from "react";
import { apiService } from "../services/apiService";

interface Props {
  flightMode: string;
  speedMultiplier: number;
  onRefresh: () => void;
}

export const FlightControls: React.FC<Props> = ({ flightMode, speedMultiplier, onRefresh }) => {
  const handleStart = async () => {
    await apiService.startSimulation(35.0);
    onRefresh();
  };

  const handlePause = async () => {
    await apiService.pauseSimulation();
    onRefresh();
  };

  const handleResume = async () => {
    await apiService.resumeSimulation();
    onRefresh();
  };

  const handleReset = async () => {
    await apiService.resetSimulation();
    onRefresh();
  };

  const handleRTH = async () => {
    await apiService.triggerRTH();
    onRefresh();
  };

  const handleEmergencyStop = async () => {
    if (confirm("CONFIRM MOTOR CUT: Drone will execute immediate emergency power cut!")) {
      await apiService.emergencyStop();
      onRefresh();
    }
  };

  const handleSpeed = async (mult: number) => {
    await apiService.setSpeedMultiplier(mult);
    onRefresh();
  };

  return (
    <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-4 backdrop-blur-md">
      <h2 className="text-sm font-semibold tracking-wider text-cyan-400 uppercase mb-3 border-b border-slate-800 pb-2">
        Flight & Sim Controls
      </h2>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 mb-3">
        <button
          onClick={handleStart}
          className="bg-emerald-600 hover:bg-emerald-500 text-white font-mono font-bold py-2 px-3 rounded text-xs transition shadow-lg shadow-emerald-950/50 flex items-center justify-center gap-1.5"
        >
          <span>▶</span> TAKEOFF
        </button>

        <button
          onClick={handlePause}
          className="bg-slate-800 hover:bg-slate-700 text-slate-200 font-mono font-bold py-2 px-3 rounded text-xs transition border border-slate-700"
        >
          ❚❚ PAUSE
        </button>

        <button
          onClick={handleResume}
          className="bg-cyan-800 hover:bg-cyan-700 text-cyan-100 font-mono font-bold py-2 px-3 rounded text-xs transition border border-cyan-600/50"
        >
          ► RESUME
        </button>

        <button
          onClick={handleRTH}
          className="bg-purple-700 hover:bg-purple-600 text-white font-mono font-bold py-2 px-3 rounded text-xs transition border border-purple-500/50"
        >
          ⌂ RTH
        </button>

        <button
          onClick={handleReset}
          className="bg-amber-800 hover:bg-amber-700 text-amber-100 font-mono font-bold py-2 px-3 rounded text-xs transition border border-amber-600/50"
        >
          ↺ RESET
        </button>

        <button
          onClick={handleEmergencyStop}
          className="bg-red-700 hover:bg-red-600 text-white font-mono font-bold py-2 px-3 rounded text-xs transition border border-red-500/50"
        >
          ⚠ STOP
        </button>
      </div>

      <div className="flex items-center justify-between text-xs font-mono pt-2 border-t border-slate-800/80">
        <span className="text-slate-400">SIMULATION ACCELERATION:</span>
        <div className="flex gap-1.5">
          {[1.0, 2.0, 5.0, 10.0].map((rate) => (
            <button
              key={rate}
              onClick={() => handleSpeed(rate)}
              className={`px-2.5 py-1 rounded font-bold transition ${
                Math.abs(speedMultiplier - rate) < 0.1
                  ? "bg-cyan-500 text-slate-950"
                  : "bg-slate-800 text-slate-400 hover:text-slate-200"
              }`}
            >
              {rate}x
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
