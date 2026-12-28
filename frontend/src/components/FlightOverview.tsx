import React from "react";
import { DroneTelemetry } from "../types/telemetry";

interface Props {
  drone: DroneTelemetry;
  missionStatus: string;
  assessment: string;
}

export const FlightOverview: React.FC<Props> = ({ drone, missionStatus, assessment }) => {
  const getFlightModeBadge = (mode: string) => {
    switch (mode) {
      case "WAYPOINT_NAV":
        return "bg-cyan-900/60 text-cyan-300 border-cyan-500/50";
      case "AVOIDANCE":
        return "bg-amber-900/60 text-amber-300 border-amber-500/50 animate-pulse";
      case "RTH":
        return "bg-purple-900/60 text-purple-300 border-purple-500/50";
      case "HOLD":
        return "bg-blue-900/60 text-blue-300 border-blue-500/50";
      case "EMERGENCY_LAND":
      case "EMERGENCY_STOP":
        return "bg-red-900/60 text-red-300 border-red-500/50 animate-pulse";
      default:
        return "bg-slate-800 text-slate-300 border-slate-700";
    }
  };

  return (
    <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-4 backdrop-blur-md">
      <div className="flex items-center justify-between mb-3 border-b border-slate-800 pb-2">
        <h2 className="text-sm font-semibold tracking-wider text-cyan-400 uppercase flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-cyan-400 animate-ping"></span>
          Flight Overview
        </h2>
        <span className={`px-2.5 py-0.5 rounded text-xs font-mono font-bold border ${getFlightModeBadge(drone.flight_mode)}`}>
          {drone.flight_mode}
        </span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 block mb-0.5 font-mono">POSITION (X, Y)</span>
          <span className="text-slate-100 font-mono font-bold text-sm">
            {drone.x.toFixed(1)}m, {drone.y.toFixed(1)}m
          </span>
          <span className="text-slate-500 text-[10px] block font-mono mt-0.5">
            {drone.latitude.toFixed(4)}°, {drone.longitude.toFixed(4)}°
          </span>
        </div>

        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 block mb-0.5 font-mono">ALTITUDE (AGL)</span>
          <span className="text-cyan-400 font-mono font-bold text-base">
            {drone.z.toFixed(1)} <span className="text-xs font-normal text-slate-400">m</span>
          </span>
          <span className="text-slate-500 text-[10px] block font-mono mt-0.5">
            Target: {drone.target_z.toFixed(0)}m
          </span>
        </div>

        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 block mb-0.5 font-mono">AIRSPEED</span>
          <span className="text-emerald-400 font-mono font-bold text-base">
            {drone.horizontal_speed.toFixed(1)} <span className="text-xs font-normal text-slate-400">m/s</span>
          </span>
          <span className="text-slate-500 text-[10px] block font-mono mt-0.5">
            Heading: {drone.heading_deg.toFixed(0)}°
          </span>
        </div>

        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 block mb-0.5 font-mono">DIST TO TARGET</span>
          <span className="text-amber-400 font-mono font-bold text-base">
            {drone.distance_to_target.toFixed(0)} <span className="text-xs font-normal text-slate-400">m</span>
          </span>
          <span className="text-slate-500 text-[10px] block font-mono mt-0.5">
            Home: {drone.distance_to_home.toFixed(0)}m
          </span>
        </div>

        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 block mb-0.5 font-mono">FLIGHT DURATION</span>
          <span className="text-slate-200 font-mono font-bold text-base">
            {Math.floor(drone.total_flight_time_s / 60)}m {(drone.total_flight_time_s % 60).toFixed(0)}s
          </span>
          <span className="text-slate-500 text-[10px] block font-mono mt-0.5">
            Traveled: {drone.total_distance_traveled_m.toFixed(0)}m
          </span>
        </div>

        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 block mb-0.5 font-mono">MISSION STATUS</span>
          <span className="text-purple-400 font-mono font-bold text-sm block truncate">
            {missionStatus}
          </span>
          <span className="text-slate-500 text-[10px] block font-mono mt-0.5">
            WP: {drone.current_waypoint_index}/{drone.total_waypoints}
          </span>
        </div>
      </div>
    </div>
  );
};
