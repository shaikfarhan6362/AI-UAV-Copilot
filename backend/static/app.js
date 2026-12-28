/**
 * AI UAV Copilot - Ground Control Station Client Controller.
 * Powers real-time WebSockets, tactical airspace canvas, SVG charting,
 * AI Copilot reasoning feeds, and scenario execution.
 */

(() => {
  // Application State
  const state = {
    connected: false,
    ws: null,
    telemetry: null,
    history: [], // stores up to 60 data points for charting
    speedMultiplier: 1.0,
    activeFailures: new Set(),
  };

  // DOM Elements Cache
  const el = {
    wsStatus: document.getElementById("wsStatus"),
    utcClock: document.getElementById("utcClock"),
    flightModeBadge: document.getElementById("flightModeBadge"),
    posXY: document.getElementById("posXY"),
    posLatLon: document.getElementById("posLatLon"),
    posAlt: document.getElementById("posAlt"),
    targetAlt: document.getElementById("targetAlt"),
    speedH: document.getElementById("speedH"),
    headingDeg: document.getElementById("headingDeg"),
    distTarget: document.getElementById("distTarget"),
    distHome: document.getElementById("distHome"),
    flightDuration: document.getElementById("flightDuration"),
    distTraveled: document.getElementById("distTraveled"),
    missionState: document.getElementById("missionState"),
    waypointProgress: document.getElementById("waypointProgress"),
    tacticalMap: document.getElementById("tacticalMap"),
    copilotAssessment: document.getElementById("copilotAssessment"),
    mlScoreFill: document.getElementById("mlScoreFill"),
    mlScoreVal: document.getElementById("mlScoreVal"),
    recommendationsList: document.getElementById("recommendationsList"),
    alertCount: document.getElementById("alertCount"),
    safetyAlertsList: document.getElementById("safetyAlertsList"),
    powerUsage: document.getElementById("powerUsage"),
    batPct: document.getElementById("batPct"),
    batProgressFill: document.getElementById("batProgressFill"),
    batVolts: document.getElementById("batVolts"),
    batCurrent: document.getElementById("batCurrent"),
    batMah: document.getElementById("batMah"),
    rthNeededPct: document.getElementById("rthNeededPct"),
    rthMarginPct: document.getElementById("rthMarginPct"),
    gpsFixBadge: document.getElementById("gpsFixBadge"),
    gpsSats: document.getElementById("gpsSats"),
    gpsHdop: document.getElementById("gpsHdop"),
    gpsSignal: document.getElementById("gpsSignal"),
    windSpeed: document.getElementById("windSpeed"),
    windDir: document.getElementById("windDir"),
    vertSpeed: document.getElementById("vertSpeed"),
    commBadge: document.getElementById("commBadge"),
    commRssi: document.getElementById("commRssi"),
    commLoss: document.getElementById("commLoss"),
    chartValAlt: document.getElementById("chartValAlt"),
    chartValBat: document.getElementById("chartValBat"),
    chartValSpd: document.getElementById("chartValSpd"),
    chartValVz: document.getElementById("chartValVz"),
    chartSvgAlt: document.getElementById("chartSvgAlt"),
    chartSvgBat: document.getElementById("chartSvgBat"),
    chartSvgSpd: document.getElementById("chartSvgSpd"),
    chartSvgVz: document.getElementById("chartSvgVz"),
  };

  // 1. WebSocket Telemetry Pipeline
  function connectWebSocket() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.host || "localhost:8000";
    const wsUrl = `${protocol}//${host}/ws/telemetry`;

    state.ws = new WebSocket(wsUrl);

    state.ws.onopen = () => {
      state.connected = true;
      el.wsStatus.textContent = "ONLINE (10Hz)";
      el.wsStatus.className = "status-tag status-online";
    };

    state.ws.onmessage = (event) => {
      try {
        const packet = JSON.parse(event.data);
        handleTelemetryPacket(packet);
      } catch (err) {
        console.error("Telemetry decode error:", err);
      }
    };

    state.ws.onclose = () => {
      state.connected = false;
      el.wsStatus.textContent = "OFFLINE";
      el.wsStatus.className = "status-tag status-offline";
      setTimeout(connectWebSocket, 2000);
    };

    state.ws.onerror = () => {
      state.ws.close();
    };
  }

  // Fallback Poller in case WebSocket blocked
  setInterval(async () => {
    if (!state.connected) {
      try {
        const res = await fetch("/api/telemetry/latest");
        if (res.ok) {
          const packet = await res.json();
          handleTelemetryPacket(packet);
        }
      } catch (e) {
        // quiet
      }
    }
  }, 1000);

  // UTC Clock
  setInterval(() => {
    const now = new Date();
    el.utcClock.textContent = `UTC: ${now.toISOString().substr(11, 8)}`;
  }, 1000);

  // 2. Telemetry Processing & UI Updates
  function handleTelemetryPacket(packet) {
    state.telemetry = packet;
    const drone = packet.drone;
    const nav = packet.navigation;
    const copilot = packet.copilot;
    const anomaly = packet.anomaly;
    const derived = packet.derived_metrics || {};

    // Update active failures set
    state.activeFailures = new Set(drone.active_failures || []);
    updateFaultButtonHighlights();

    // 1. Flight Overview
    el.flightModeBadge.textContent = drone.flight_mode;
    el.flightModeBadge.className = `status-tag ${getModeClass(drone.flight_mode)}`;

    el.posXY.textContent = `${drone.x.toFixed(1)}m, ${drone.y.toFixed(1)}m`;
    el.posLatLon.textContent = `${drone.latitude.toFixed(4)}°, ${drone.longitude.toFixed(4)}°`;
    el.posAlt.textContent = `${drone.z.toFixed(1)} m`;
    el.targetAlt.textContent = `Target: ${drone.target_z.toFixed(0)}m`;
    el.speedH.textContent = `${drone.horizontal_speed.toFixed(1)} m/s`;
    el.headingDeg.textContent = `Heading: ${drone.heading_deg.toFixed(0)}°`;
    el.distTarget.textContent = `${drone.distance_to_target.toFixed(0)} m`;
    el.distHome.textContent = `Home: ${drone.distance_to_home.toFixed(0)}m`;

    const mins = Math.floor(drone.total_flight_time_s / 60);
    const secs = Math.floor(drone.total_flight_time_s % 60);
    el.flightDuration.textContent = `${mins}m ${secs}s`;
    el.distTraveled.textContent = `Dist: ${drone.total_distance_traveled_m.toFixed(0)}m`;

    el.missionState.textContent = nav.is_mission_complete ? "COMPLETED" : nav.is_mission_active ? "EN ROUTE" : "STANDBY";
    el.waypointProgress.textContent = `WP: ${nav.current_wp_index} / ${nav.total_waypoints}`;

    // 2. AI Copilot
    el.copilotAssessment.textContent = copilot.assessment;
    el.copilotAssessment.className = `copilot-assessment ${getAssessmentClass(copilot.assessment)}`;

    const mlPct = Math.min(100, Math.round(anomaly.ml_anomaly_score * 100));
    el.mlScoreVal.textContent = `${mlPct}%`;
    el.mlScoreFill.style.width = `${mlPct}%`;
    el.mlScoreFill.style.background = mlPct > 60 ? "var(--accent-red)" : mlPct > 35 ? "var(--accent-amber)" : "var(--accent-emerald)";

    renderRecommendations(copilot.active_recommendations);
    renderSafetyAlerts(anomaly.alerts);

    // 3. Avionics Telemetry
    el.powerUsage.textContent = `${drone.power_consumption_w.toFixed(0)} W`;
    el.batPct.textContent = `${drone.battery_percentage.toFixed(1)}%`;
    el.batProgressFill.style.width = `${Math.max(0, Math.min(100, drone.battery_percentage))}%`;
    el.batProgressFill.style.background = drone.battery_percentage > 25 ? "var(--accent-emerald)" : "var(--accent-red)";
    el.batVolts.textContent = `${drone.battery_voltage.toFixed(2)} V`;
    el.batCurrent.textContent = `${drone.battery_current_a.toFixed(1)} A`;
    el.batMah.textContent = `${drone.battery_consumed_mah.toFixed(0)} mAh`;

    el.rthNeededPct.textContent = `${derived.pct_needed_to_rth?.toFixed(1) || 0}%`;
    const margin = derived.rth_reserve_margin_pct || 0;
    el.rthMarginPct.textContent = `Margin: ${margin.toFixed(1)}%`;
    el.rthMarginPct.style.color = margin < 12 ? "var(--accent-amber)" : "var(--accent-emerald)";

    el.gpsFixBadge.textContent = drone.gps_status;
    el.gpsFixBadge.className = `status-tag ${drone.gps_status === "FIX_3D" ? "status-online" : "status-offline"}`;
    el.gpsSats.textContent = drone.gps_satellites;
    el.gpsHdop.textContent = drone.gps_hdop.toFixed(2);
    el.gpsSignal.textContent = `${drone.gps_signal_strength_pct.toFixed(0)}%`;

    el.windSpeed.textContent = `${drone.wind_speed_ms.toFixed(1)} m/s`;
    el.windDir.textContent = `${drone.wind_direction_deg.toFixed(0)}°`;
    el.vertSpeed.textContent = `${drone.vz.toFixed(1)} m/s`;
    el.vertSpeed.style.color = drone.vz < -3.0 ? "var(--accent-red)" : "var(--text-primary)";

    el.commBadge.textContent = drone.comm_connected ? "LINK NOMINAL" : "LINK LOST";
    el.commBadge.className = `status-tag ${drone.comm_connected ? "status-online" : "status-offline"}`;
    el.commRssi.textContent = `${drone.comm_rssi_dbm.toFixed(1)} dBm`;
    el.commLoss.textContent = `${drone.comm_packet_loss_pct.toFixed(1)}%`;

    // 4. Update Tactical Map
    renderTacticalMap(drone, nav);

    // 5. Update Time Series Charts
    state.history.push({
      alt: drone.z,
      bat: drone.battery_percentage,
      spd: drone.horizontal_speed,
      vz: drone.vz,
    });
    if (state.history.length > 50) state.history.shift();
    updateCharts(drone);
  }

  function getModeClass(mode) {
    if (mode === "WAYPOINT_NAV") return "status-online";
    if (mode === "AVOIDANCE") return "assessment-warning";
    if (mode === "RTH") return "assessment-warning";
    if (mode.includes("EMERGENCY")) return "status-offline";
    return "status-online";
  }

  function getAssessmentClass(ass) {
    if (ass.includes("NOMINAL") || ass.includes("ACCOMPLISHED")) return "assessment-nominal";
    if (ass.includes("WARNING") || ass.includes("DEFICIT") || ass.includes("WEATHER")) return "assessment-warning";
    return "assessment-critical";
  }

  function renderRecommendations(recs) {
    if (!recs || recs.length === 0) {
      el.recommendationsList.innerHTML = `
        <div class="rec-card">
          <div class="rec-header">
            <span>System Nominal</span>
            <span class="rec-badge">INFO</span>
          </div>
          <p class="rec-rationale">All UAV telemetry, battery discharge, GNSS geometry, and flight envelopes are operating within certified tolerances.</p>
          <div class="rec-action">RECOMMENDED: Continue active mission corridor navigation.</div>
        </div>
      `;
      return;
    }

    el.recommendationsList.innerHTML = recs
      .map(
        (r) => `
      <div class="rec-card ${r.urgency === "CRITICAL" ? "critical" : r.urgency === "HIGH" ? "high" : ""}">
        <div class="rec-header">
          <span>${r.title}</span>
          <span class="rec-badge">${r.urgency}</span>
        </div>
        <p class="rec-rationale">
          <strong style="color: var(--accent-cyan); display:block; margin-bottom:2px;">ENGINEERING RATIONALE:</strong>
          ${r.explanation}
        </p>
        <div class="rec-action">
          <strong style="color: var(--text-primary); display:block; margin-bottom:2px;">RECOMMENDED ACTION:</strong>
          ${r.recommended_action}
          ${r.executed ? '<span style="color: var(--accent-cyan); font-weight:700; margin-left:6px;">[AUTONOMOUSLY ENGAGED]</span>' : ""}
        </div>
      </div>
    `
      )
      .join("");
  }

  function renderSafetyAlerts(alerts) {
    el.alertCount.textContent = alerts ? alerts.length : 0;
    if (!alerts || alerts.length === 0) {
      el.safetyAlertsList.innerHTML = '<span style="color: var(--text-dim);">No active safety violations.</span>';
      return;
    }

    el.safetyAlertsList.innerHTML = alerts
      .map(
        (a) => `
      <div style="display: flex; justify-content: space-between; padding: 2px 4px; border-radius: 3px; background: rgba(0,0,0,0.3);">
        <span style="color: ${a.severity === "CRITICAL" ? "var(--accent-red)" : "var(--accent-amber)"}; font-weight: 700;">
          [${a.severity}] ${a.condition}
        </span>
      </div>
    `
      )
      .join("");
  }

  // 3. Tactical Map Canvas Renderer
  function renderTacticalMap(drone, nav) {
    const canvas = el.tacticalMap;
    const ctx = canvas.getContext("2d");
    const width = canvas.width;
    const height = canvas.height;
    const worldSize = 1000.0;

    const toX = (x) => (x / worldSize) * width;
    const toY = (y) => height - (y / worldSize) * height; // cartesian inversion

    // Background
    ctx.fillStyle = "#040811";
    ctx.fillRect(0, 0, width, height);

    // 1. Grid lines (every 100m)
    ctx.strokeStyle = "rgba(30, 41, 59, 0.5)";
    ctx.lineWidth = 1;
    for (let p = 100; p < worldSize; p += 100) {
      const cx = toX(p);
      const cy = toY(p);

      ctx.beginPath();
      ctx.moveTo(cx, 0);
      ctx.lineTo(cx, height);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(0, cy);
      ctx.lineTo(width, cy);
      ctx.stroke();

      ctx.fillStyle = "rgba(100, 116, 139, 0.4)";
      ctx.font = "9px monospace";
      ctx.fillText(`${p}m`, cx + 3, height - 6);
      ctx.fillText(`${p}m`, 6, cy - 3);
    }

    // 2. Obstacles with Bounding Volumes & Safety Buffers
    (nav.obstacles || []).forEach((obs) => {
      const ox = toX(obs.x);
      const oy = toY(obs.y);
      const radPix = (obs.radius / worldSize) * width;
      const bufPix = (obs.effective_radius / worldSize) * width;

      // Outer Safety Buffer Ring
      ctx.beginPath();
      ctx.arc(ox, oy, bufPix, 0, Math.PI * 2);
      ctx.fillStyle = obs.is_dynamic ? "rgba(239, 68, 68, 0.12)" : "rgba(245, 158, 11, 0.08)";
      ctx.fill();
      ctx.strokeStyle = obs.is_dynamic ? "rgba(239, 68, 68, 0.5)" : "rgba(245, 158, 11, 0.4)";
      ctx.setLineDash([4, 4]);
      ctx.stroke();
      ctx.setLineDash([]);

      // Inner Core Solid
      ctx.beginPath();
      ctx.arc(ox, oy, radPix, 0, Math.PI * 2);
      ctx.fillStyle = obs.is_dynamic ? "rgba(239, 68, 68, 0.65)" : "rgba(245, 158, 11, 0.45)";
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

    // 3. Original Planned Route (Amber dashed line)
    if (nav.original_route && nav.original_route.length >= 2) {
      ctx.beginPath();
      ctx.setLineDash([6, 6]);
      ctx.strokeStyle = "rgba(245, 158, 11, 0.6)";
      ctx.lineWidth = 1.8;
      nav.original_route.forEach((pt, i) => {
        const px = toX(pt[0]);
        const py = toY(pt[1]);
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // 4. Active Recalculated Route (Vibrant Cyan solid)
    if (nav.active_route && nav.active_route.length >= 2) {
      ctx.beginPath();
      ctx.strokeStyle = "#00f0ff";
      ctx.lineWidth = 2.5;
      nav.active_route.forEach((pt, i) => {
        const px = toX(pt[0]);
        const py = toY(pt[1]);
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();

      // Waypoint Pins
      nav.active_route.forEach((pt, i) => {
        const px = toX(pt[0]);
        const py = toY(pt[1]);
        ctx.beginPath();
        ctx.arc(px, py, i === nav.current_wp_index ? 5.5 : 3.5, 0, Math.PI * 2);
        ctx.fillStyle = i === nav.current_wp_index ? "#f59e0b" : "#00f0ff";
        ctx.fill();
      });
    }

    // 5. Breadcrumb Flight Trail (Emerald Green)
    if (nav.flight_trail && nav.flight_trail.length >= 2) {
      ctx.beginPath();
      ctx.strokeStyle = "rgba(16, 185, 129, 0.55)";
      ctx.lineWidth = 1.5;
      nav.flight_trail.forEach((pt, i) => {
        const px = toX(pt[0]);
        const py = toY(pt[1]);
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();
    }

    // 6. Home Base Marker
    const hx = toX(drone.home_x);
    const hy = toY(drone.home_y);
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2;
    ctx.strokeRect(hx - 8, hy - 8, 16, 16);
    ctx.fillStyle = "rgba(56, 189, 248, 0.25)";
    ctx.fillRect(hx - 8, hy - 8, 16, 16);
    ctx.fillStyle = "#38bdf8";
    ctx.font = "10px monospace";
    ctx.fillText("HOME", hx, hy + 18);

    // 7. Destination Marker
    if (nav.active_route && nav.active_route.length > 0) {
      const dest = nav.active_route[nav.active_route.length - 1];
      const dx = toX(dest[0]);
      const dy = toY(dest[1]);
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

    // 8. Drone Heading & Sensor Cone
    const dx = toX(drone.x);
    const dy = toY(drone.y);
    const headingRad = (drone.heading_deg * Math.PI) / 180.0;

    // Sensor Range Circle (85m)
    const sensPix = (85.0 / worldSize) * width;
    ctx.beginPath();
    ctx.arc(dx, dy, sensPix, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(0, 240, 255, 0.15)";
    ctx.lineWidth = 1;
    ctx.stroke();

    // Drone Triangle
    ctx.save();
    ctx.translate(dx, dy);
    ctx.rotate(headingRad);

    ctx.beginPath();
    ctx.moveTo(0, -12);
    ctx.lineTo(8, 8);
    ctx.lineTo(0, 4);
    ctx.lineTo(-8, 8);
    ctx.closePath();

    ctx.fillStyle = "#00f0ff";
    ctx.fill();
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.restore();
  }

  // Map Click: Injects dynamic obstacle at click location!
  el.tacticalMap.addEventListener("click", async (e) => {
    const rect = el.tacticalMap.getBoundingClientRect();
    const px = e.clientX - rect.left;
    const py = e.clientY - rect.top;
    const wx = (px / el.tacticalMap.width) * 1000.0;
    const wy = (1.0 - py / el.tacticalMap.height) * 1000.0;

    await fetch("/api/obstacles/add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ x: wx, y: wy, radius: 25.0 }),
    });
  });

  // 4. SVG Telemetry Sparklines
  function updateCharts(drone) {
    el.chartValAlt.textContent = `${drone.z.toFixed(1)} m`;
    el.chartValBat.textContent = `${drone.battery_percentage.toFixed(1)}%`;
    el.chartValSpd.textContent = `${drone.horizontal_speed.toFixed(1)} m/s`;
    el.chartValVz.textContent = `${drone.vz.toFixed(1)} m/s`;

    if (state.history.length < 2) return;

    renderSparkline(el.chartSvgAlt, (p) => p.alt, 0, 70, 55, 240);
    renderSparkline(el.chartSvgBat, (p) => p.bat, 0, 100, 55, 240);
    renderSparkline(el.chartSvgSpd, (p) => p.spd, 0, 18, 55, 240);
    renderSparkline(el.chartSvgVz, (p) => p.vz, -5, 5, 55, 240);
  }

  function renderSparkline(svgEl, accessor, minVal, maxVal, height, width) {
    const pts = state.history.map((p, i) => {
      const x = (i / (state.history.length - 1)) * (width - 8) + 4;
      const val = Math.max(minVal, Math.min(maxVal, accessor(p)));
      const y = height - 4 - ((val - minVal) / (maxVal - minVal)) * (height - 8);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });

    const polyline = svgEl.querySelector("polyline");
    if (polyline) polyline.setAttribute("points", pts.join(" "));
  }

  // 5. Simulation & Scenario Controls Handlers
  document.getElementById("btnTakeoff").addEventListener("click", async () => {
    await fetch("/api/simulation/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ altitude: 35.0 }),
    });
  });

  document.getElementById("btnPause").addEventListener("click", async () => {
    await fetch("/api/simulation/pause", { method: "POST" });
  });

  document.getElementById("btnResume").addEventListener("click", async () => {
    await fetch("/api/simulation/resume", { method: "POST" });
  });

  document.getElementById("btnRth").addEventListener("click", async () => {
    await fetch("/api/missions/rth", { method: "POST" });
  });

  document.getElementById("btnReset").addEventListener("click", async () => {
    await fetch("/api/simulation/reset", { method: "POST" });
    state.history = [];
  });

  document.getElementById("btnStop").addEventListener("click", async () => {
    if (confirm("CONFIRM MOTOR CUT: Drone will execute emergency power cut!")) {
      await fetch("/api/simulation/emergency-stop", { method: "POST" });
    }
  });

  // Speed Multiplier Buttons
  document.querySelectorAll(".btn-speed").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const mult = parseFloat(btn.dataset.speed);
      await fetch("/api/simulation/speed", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ multiplier: mult }),
      });
      document.querySelectorAll(".btn-speed").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
  });

  // Scenario Buttons
  document.querySelectorAll(".scenario-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const scId = btn.dataset.scenario;
      await fetch("/api/scenarios/load", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario_id: scId }),
      });
    });
  });

  // Fault Injections
  document.querySelectorAll(".btn-fault").forEach((btn) => {
    const fault = btn.dataset.fault;
    if (!fault) return;
    btn.addEventListener("click", async () => {
      const isActive = state.activeFailures.has(fault);
      if (isActive) {
        await fetch("/api/failures/clear", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ failure_type: fault }),
        });
      } else {
        await fetch("/api/failures/inject", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ failure_type: fault }),
        });
      }
    });
  });

  function updateFaultButtonHighlights() {
    document.querySelectorAll(".btn-fault").forEach((btn) => {
      const fault = btn.dataset.fault;
      if (!fault) return;
      if (state.activeFailures.has(fault)) {
        btn.classList.add("active");
      } else {
        btn.classList.remove("active");
      }
    });
  }

  // Dynamic Obstacle Controls
  document.getElementById("btnAddObstacle").addEventListener("click", async () => {
    const x = 200 + Math.random() * 350;
    const y = 200 + Math.random() * 350;
    await fetch("/api/obstacles/add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ x, y, radius: 25.0 }),
    });
  });

  document.getElementById("btnClearObstacles").addEventListener("click", async () => {
    await fetch("/api/obstacles/clear", { method: "POST" });
  });

  // Initialize
  connectWebSocket();
})();
