import React from "react";
import { DroneTelemetry, DerivedMetrics } from "../types/telemetry";

interface Props {
  drone: DroneTelemetry;
  metrics: DerivedMetrics;
}

export const TelemetryDisplay: React.FC<Props> = ({ drone, metrics }) => {
  const getBatteryColor = (pct: number) => {
    if (pct > 50) return "text-emerald-400";
    if (pct > 25) return "text-amber-400";
    return "text-red-400 animate-pulse";
  };

  const getGpsBadge = (status: string, sats: number) => {
    if (status === "FIX_3D") return "bg-emerald-950/80 text-emerald-300 border-emerald-600/40";
    if (status === "FIX_2D") return "bg-amber-950/80 text-amber-300 border-amber-600/40";
    return "bg-red-950/80 text-red-300 border-red-600/40 animate-pulse";
  };

  return (
    <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-4 backdrop-blur-md">
      <h2 className="text-sm font-semibold tracking-wider text-cyan-400 uppercase mb-3 border-b border-slate-800 pb-2">
        Avionics Telemetry
      </h2>

      <div className="space-y-3 text-xs">
        {/* Battery Telemetry */}
        <div className="bg-slate-950/60 p-3 rounded border border-slate-800/80">
          <div className="flex justify-between items-center mb-1.5 font-mono">
            <span className="text-slate-400">BATTERY SUBSYSTEM</span>
            <span className={`font-bold text-sm ${getBatteryColor(drone.battery_percentage)}`}>
              {drone.battery_percentage.toFixed(1)}%
            </span>
          </div>
          {/* Battery bar */}
          <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden mb-2">
            <div
              className={`h-full transition-all duration-300 ${
                drone.battery_percentage > 25 ? "bg-emerald-400" : "bg-red-500"
              }`}
              style={{ width: `${Math.max(0, Math.min(100, drone.battery_percentage))}%` }}
            />
          </div>
          <div className="grid grid-cols-3 gap-1 font-mono text-[11px] text-slate-300">
            <div>
              <span className="text-slate-500 block">VOLTAGE</span>
              {drone.battery_voltage.toFixed(2)} V
            </div>
            <div>
              <span className="text-slate-500 block">CURRENT</span>
              {drone.battery_current_a.toFixed(1)} A
            </div>
            <div>
              <span className="text-slate-500 block">POWER</span>
              {drone.power_consumption_w.toFixed(0)} W
            </div>
          </div>
          <div className="mt-2 pt-1.5 border-t border-slate-800/60 flex justify-between font-mono text-[10px] text-slate-400">
            <span>RTH Needed: {metrics.pct_needed_to_rth?.toFixed(1) ?? 0}%</span>
            <span className={metrics.rth_reserve_margin_pct < 12 ? "text-amber-400 font-bold" : "text-emerald-400"}>
              Margin: {metrics.rth_reserve_margin_pct?.toFixed(1) ?? 0}%
            </span>
          </div>
        </div>

        {/* GPS Subsystem */}
        <div className="bg-slate-950/60 p-3 rounded border border-slate-800/80">
          <div className="flex justify-between items-center mb-2 font-mono">
            <span className="text-slate-400">GNSS / SATELLITE FIX</span>
            <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${getGpsBadge(drone.gps_status, drone.gps_satellites)}`}>
              {drone.gps_status}
            </span>
          </div>
          <div className="grid grid-cols-3 gap-1 font-mono text-[11px] text-slate-300">
            <div>
              <span className="text-slate-500 block">SATELLITES</span>
              {drone.gps_satellites}
            </div>
            <div>
              <span className="text-slate-500 block">HDOP</span>
              {drone.gps_hdop.toFixed(2)}
            </div>
            <div>
              <span className="text-slate-500 block">SIGNAL</span>
              {drone.gps_signal_strength_pct.toFixed(0)}%
            </div>
          </div>
        </div>

        {/* Aerodynamics & Wind */}
        <div className="bg-slate-950/60 p-3 rounded border border-slate-800/80">
          <span className="text-slate-400 block mb-2 font-mono">ENVIRONMENT & SINK RATE</span>
          <div className="grid grid-cols-3 gap-1 font-mono text-[11px] text-slate-300">
            <div>
              <span className="text-slate-500 block">WIND SPEED</span>
              <span className={drone.wind_speed_ms > 14 ? "text-amber-400 font-bold" : ""}>
                {drone.wind_speed_ms.toFixed(1)} m/s
              </span>
            </div>
            <div>
              <span className="text-slate-500 block">WIND DIR</span>
              {drone.wind_direction_deg.toFixed(0)}°
            </div>
            <div>
              <span className="text-slate-500 block">VERT SPEED</span>
              <span className={drone.vz < -3.0 ? "text-red-400 font-bold animate-pulse" : ""}>
                {drone.vz.toFixed(1)} m/s
              </span>
            </div>
          </div>
        </div>

        {/* Communications Link */}
        <div className="bg-slate-950/60 p-3 rounded border border-slate-800/80">
          <div className="flex justify-between items-center mb-2 font-mono">
            <span className="text-slate-400">RF TELEMETRY LINK</span>
            <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
              drone.comm_connected ? "bg-emerald-950/80 text-emerald-300 border-emerald-600/40" : "bg-red-950/80 text-red-300 border-red-600/40"
            }`}>
              {drone.comm_connected ? "LINK NOMINAL" : "LINK DOWN"}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-1 font-mono text-[11px] text-slate-300">
            <div>
              <span className="text-slate-500 block">SIGNAL (RSSI)</span>
              {drone.comm_rssi_dbm.toFixed(1)} dBm
            </div>
            <div>
              <span className="text-slate-500 block">PACKET LOSS</span>
              {drone.comm_packet_loss_pct.toFixed(1)}%
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
