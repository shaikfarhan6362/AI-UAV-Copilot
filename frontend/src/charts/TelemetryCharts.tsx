import React from "react";

interface TelemetryPoint {
  time: number;
  alt: number;
  bat: number;
  spd: number;
  vz: number;
}

interface Props {
  dataPoints: TelemetryPoint[];
}

export const TelemetryCharts: React.FC<Props> = ({ dataPoints }) => {
  const points = dataPoints.slice(-40); // display last 40 points

  const renderSparkline = (
    accessor: (p: TelemetryPoint) => number,
    color: string,
    minVal: number,
    maxVal: number,
    unit: string
  ) => {
    if (points.length < 2) {
      return (
        <div className="h-16 flex items-center justify-center text-[10px] text-slate-600 font-mono">
          Accumulating flight telemetry...
        </div>
      );
    }

    const width = 240;
    const height = 48;
    const padding = 4;

    const coords = points.map((p, i) => {
      const x = padding + (i / (points.length - 1)) * (width - 2 * padding);
      const val = accessor(p);
      const clamped = Math.max(minVal, Math.min(maxVal, val));
      const y = height - padding - ((clamped - minVal) / (maxVal - minVal)) * (height - 2 * padding);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });

    const currentVal = accessor(points[points.length - 1]);

    return (
      <div className="relative">
        <div className="flex justify-between items-center text-[11px] font-mono mb-1">
          <span className="text-slate-400">{unit}</span>
          <span className="font-bold text-slate-200">{currentVal.toFixed(1)}</span>
        </div>
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-12 bg-slate-950/70 rounded border border-slate-850">
          <polyline fill="none" stroke={color} strokeWidth="1.8" points={coords.join(" ")} />
        </svg>
      </div>
    );
  };

  return (
    <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-4 backdrop-blur-md">
      <h2 className="text-sm font-semibold tracking-wider text-cyan-400 uppercase mb-3 border-b border-slate-800 pb-2">
        Telemetry Analytics & Trends
      </h2>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 text-[10px] font-mono uppercase block mb-1">Altitude MSL (m)</span>
          {renderSparkline((p) => p.alt, "#00f0ff", 0, 80, "ALT")}
        </div>

        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 text-[10px] font-mono uppercase block mb-1">Battery Level (%)</span>
          {renderSparkline((p) => p.bat, "#10b981", 0, 100, "BAT")}
        </div>

        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 text-[10px] font-mono uppercase block mb-1">Ground Speed (m/s)</span>
          {renderSparkline((p) => p.spd, "#f59e0b", 0, 18, "SPD")}
        </div>

        <div className="bg-slate-950/60 p-2.5 rounded border border-slate-800/80">
          <span className="text-slate-400 text-[10px] font-mono uppercase block mb-1">Vertical Velocity (m/s)</span>
          {renderSparkline((p) => p.vz, "#a855f7", -5, 5, "VVI")}
        </div>
      </div>
    </div>
  );
};
