import React, { useRef, useEffect } from "react";
import { DroneTelemetry, NavigationSummary } from "../types/telemetry";

interface Props {
  drone: DroneTelemetry;
  navigation: NavigationSummary;
  onMapClick?: (x: number, y: number) => void;
}

export const TacticalMap: React.FC<Props> = ({ drone, navigation, onMapClick }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    const worldSize = 1000.0; // 1000m x 1000m

    // Transform world coordinates to canvas pixels
    const toCanvasX = (wx: number) => (wx / worldSize) * width;
    const toCanvasY = (wy: number) => height - (wy / worldSize) * height; // Invert Y for cartesian coordinates

    // Clear background
    ctx.fillStyle = "#070b13";
    ctx.fillRect(0, 0, width, height);

    // 1. Grid Lines (every 100m)
    ctx.strokeStyle = "rgba(30, 41, 59, 0.6)";
    ctx.lineWidth = 1;
    for (let pos = 100; pos < worldSize; pos += 100) {
      const cx = toCanvasX(pos);
      const cy = toCanvasY(pos);

      ctx.beginPath();
      ctx.moveTo(cx, 0);
      ctx.lineTo(cx, height);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(0, cy);
      ctx.lineTo(width, cy);
      ctx.stroke();

      // Grid labels
      ctx.fillStyle = "rgba(100, 116, 139, 0.4)";
      ctx.font = "9px monospace";
      ctx.fillText(`${pos}m`, cx + 3, height - 6);
      ctx.fillText(`${pos}m`, 6, cy - 3);
    }

    // 2. Obstacles (with safety buffers)
    navigation.obstacles.forEach((obs) => {
      const ox = toCanvasX(obs.x);
      const oy = toCanvasY(obs.y);
      const radPix = (obs.radius / worldSize) * width;
      const bufPix = (obs.effective_radius / worldSize) * width;

      // Outer Safety Buffer Ring
      ctx.beginPath();
      ctx.arc(ox, oy, bufPix, 0, Math.PI * 2);
      ctx.fillStyle = obs.is_dynamic ? "rgba(239, 68, 68, 0.12)" : "rgba(245, 158, 11, 0.08)";
      ctx.fill();
      ctx.strokeStyle = obs.is_dynamic ? "rgba(239, 68, 68, 0.4)" : "rgba(245, 158, 11, 0.3)";
      ctx.setLineDash([4, 4]);
      ctx.stroke();
      ctx.setLineDash([]);

      // Inner Core Solid Obstacle
      ctx.beginPath();
      ctx.arc(ox, oy, radPix, 0, Math.PI * 2);
      ctx.fillStyle = obs.is_dynamic ? "rgba(239, 68, 68, 0.6)" : "rgba(245, 158, 11, 0.45)";
      ctx.fill();
      ctx.strokeStyle = obs.is_dynamic ? "#ef4444" : "#f59e0b";
      ctx.lineWidth = 1.5;
      ctx.stroke();

      // Label
      ctx.fillStyle = "#cbd5e1";
      ctx.font = "9px monospace";
      ctx.textAlign = "center";
      ctx.fillText(obs.id, ox, oy - radPix - 4);
    });

    // 3. Original Planned Route (Amber dashed)
    if (navigation.original_route.length >= 2) {
      ctx.beginPath();
      ctx.setLineDash([6, 6]);
      ctx.strokeStyle = "rgba(245, 158, 11, 0.6)";
      ctx.lineWidth = 1.8;
      navigation.original_route.forEach((pt, i) => {
        const px = toCanvasX(pt[0]);
        const py = toCanvasY(pt[1]);
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // 4. Active Recalculated Route (Vibrant Cyan)
    if (navigation.active_route.length >= 2) {
      ctx.beginPath();
      ctx.strokeStyle = "#00f0ff";
      ctx.lineWidth = 2.5;
      navigation.active_route.forEach((pt, i) => {
        const px = toCanvasX(pt[0]);
        const py = toCanvasY(pt[1]);
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();

      // Waypoint nodes
      navigation.active_route.forEach((pt, i) => {
        const px = toCanvasX(pt[0]);
        const py = toCanvasY(pt[1]);
        ctx.beginPath();
        ctx.arc(px, py, i === navigation.current_wp_index ? 5 : 3.5, 0, Math.PI * 2);
        ctx.fillStyle = i === navigation.current_wp_index ? "#f59e0b" : "#00f0ff";
        ctx.fill();
      });
    }

    // 5. Breadcrumb Flight Trail (Emerald Green)
    if (navigation.flight_trail.length >= 2) {
      ctx.beginPath();
      ctx.strokeStyle = "rgba(16, 185, 129, 0.5)";
      ctx.lineWidth = 1.5;
      navigation.flight_trail.forEach((pt, i) => {
        const px = toCanvasX(pt[0]);
        const py = toCanvasY(pt[1]);
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();
    }

    // 6. Home Base Marker
    const hx = toCanvasX(drone.home_x);
    const hy = toCanvasY(drone.home_y);
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2;
    ctx.strokeRect(hx - 8, hy - 8, 16, 16);
    ctx.fillStyle = "rgba(56, 189, 248, 0.3)";
    ctx.fillRect(hx - 8, hy - 8, 16, 16);
    ctx.fillStyle = "#38bdf8";
    ctx.font = "10px monospace";
    ctx.fillText("HOME", hx, hy + 18);

    // 7. Destination Marker
    if (navigation.active_route.length > 0) {
      const dest = navigation.active_route[navigation.active_route.length - 1];
      const dx = toCanvasX(dest[0]);
      const dy = toCanvasY(dest[1]);
      ctx.beginPath();
      ctx.arc(dx, dy, 7, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(168, 85, 247, 0.6)";
      ctx.fill();
      ctx.strokeStyle = "#c084fc";
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = "#c084fc";
      ctx.fillText("GOAL", dx, dy - 12);
    }

    // 8. Drone Icon with Heading & Sensor Field
    const dx = toCanvasX(drone.x);
    const dy = toCanvasY(drone.y);
    const headingRad = (drone.heading_deg * Math.PI) / 180.0;

    // Sensor Field Range Circle (85m)
    const sensPix = (85.0 / worldSize) * width;
    ctx.beginPath();
    ctx.arc(dx, dy, sensPix, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(0, 240, 255, 0.15)";
    ctx.lineWidth = 1;
    ctx.stroke();

    // Drone Triangle
    ctx.save();
    ctx.translate(dx, dy);
    // Heading in aero convention: 0 is North (+Y, upward in canvas)
    ctx.rotate(headingRad);

    ctx.beginPath();
    ctx.moveTo(0, -12); // nose
    ctx.lineTo(8, 8);   // right motor
    ctx.lineTo(0, 4);   // tail center
    ctx.lineTo(-8, 8);  // left motor
    ctx.closePath();

    ctx.fillStyle = "#00f0ff";
    ctx.fill();
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.restore();
  }, [drone, navigation]);

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!onMapClick || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const px = e.clientX - rect.left;
    const py = e.clientY - rect.top;
    const wx = (px / canvasRef.current.width) * 1000.0;
    const wy = (1.0 - py / canvasRef.current.height) * 1000.0;
    onMapClick(wx, wy);
  };

  return (
    <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-3 backdrop-blur-md flex flex-col items-center">
      <div className="w-full flex justify-between items-center mb-2 px-1 text-xs font-mono">
        <span className="text-cyan-400 font-bold uppercase">Tactical Airspace Map (1000m x 1000m)</span>
        <div className="flex gap-3 text-[10px] text-slate-400">
          <span className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-cyan-400 inline-block"></span> Active Path
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2 h-0.5 border-t border-dashed border-amber-400 inline-block"></span> Original
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2 h-2 rounded-full bg-amber-500 inline-block"></span> Obstacles
          </span>
        </div>
      </div>
      <div className="relative w-full aspect-square max-w-[550px] rounded overflow-hidden border border-slate-800">
        <canvas
          ref={canvasRef}
          width={550}
          height={550}
          onClick={handleCanvasClick}
          className="w-full h-full cursor-crosshair"
        />
      </div>
      <span className="text-[10px] text-slate-500 font-mono mt-1.5">
        Click map to inject dynamic obstacle or inspect tactical coordinates
      </span>
    </div>
  );
};
