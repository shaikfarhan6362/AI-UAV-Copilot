# AI UAV Copilot

A simulation-first, modular AI UAV Copilot prototype designed to monitor unmanned aerial vehicle (UAV) telemetry in real time, detect abnormal flight conditions, compute collision-free navigation routes, and provide explainable safety recommendations.

> **Disclaimer:** This project is an educational simulation-first engineering prototype, not a certified flight controller for real-world aircraft.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Problem Statement](#problem-statement)
- [Objectives](#objectives)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Algorithms Used](#algorithms-used)
- [Technologies and Libraries](#technologies-and-libraries)
- [Project Folder Structure](#project-folder-structure)
- [Installation Instructions](#installation-instructions)
- [Running the Application](#running-the-application)
- [Running Automated Tests](#running-automated-tests)
- [Available Simulation Scenarios](#available-simulation-scenarios)
- [Screenshots](#screenshots)
- [Current Limitations and Future Improvements](#current-limitations-and-future-improvements)

---

## Project Overview

The **AI UAV Copilot** acts as an intelligent assistant for UAV operators. Running on a 10 Hz asynchronous simulation loop, it combines kinematic UAV modeling, occupancy-grid A* pathfinding with dynamic obstacle avoidance, a validated telemetry pipeline with WebSocket streaming, hybrid machine learning + rule-based anomaly detection, and a deterministic decision engine that explains the rationale behind every alert and autonomous intervention.

---

## Problem Statement

Operating unmanned aerial vehicles in dynamic environments exposes operators to high cognitive load when abnormal events occur—such as rapid battery drain, GPS loss, uncontrolled descent, high crosswinds, communication dropouts, or unexpected obstacles. Relying solely on raw telemetry dashboards forces operators to diagnose problems and plan corrective actions manually under time pressure.

This project addresses that gap by pairing a live flight simulation with automated anomaly detection, real-time route recalculation, and an explainable copilot decision layer.

---

## Objectives

- Build a physics-grounded, continuously updating UAV flight simulation loop with realistic constraints (acceleration limits, velocity clamps, battery discharge, wind disturbances, and fault injection).
- Implement real autonomous navigation using A* pathfinding, obstacle safety margins, collision checking, dynamic rerouting, waypoint following, and Return-To-Home (RTH).
- Stream validated telemetry and rolling historical metrics from backend to dashboard over WebSockets.
- Combine unsupervised machine learning (Isolation Forest) with deterministic aeronautical safety rules to detect `NORMAL`, `WARNING`, and `CRITICAL` conditions.
- Provide an explainable AI Copilot decision engine that reports *what* happened, *why* it matters, and *what* corrective action to take (with optional autonomous intervention).
- Offer an interactive Ground Control Station dashboard and a suite of automated unit, API, and end-to-end scenario tests.

---

## Key Features

- **Continuous UAV Simulation Engine**
  - Tracks metric position `(x, y, z)`, projected WGS-84 `(latitude, longitude)`, velocity, acceleration, heading, acceleration-derived pitch/roll tilt, battery state, GPS integrity, RF link metrics, wind state, and active failures.
  - Smooth waypoint deceleration ramps, horizontal/vertical rate limits, aerodynamic drag, wind gusts, and a non-linear 4S LiPo discharge curve with load voltage sag.
  - Supports arm/takeoff, hold, return-to-home, landing, emergency stop, pause/resume, reset, and simulation speed scaling (`0.1x`–`10x`).
- **Autonomous Navigation & Obstacle Avoidance**
  - 2D occupancy grid (1000 m × 1000 m airspace at 10 m resolution) with inflated obstacle safety buffers (default 15 m).
  - 8-connected A* pathfinding with corner-cutting prevention and line-of-sight path smoothing.
  - Forward radar-horizon scanning (85 m radius) that detects obstructions on upcoming legs, triggers dynamic A* recalculation, switches mode to `AVOIDANCE`, and prevents routes from penetrating obstacles.
  - Collision-free Return-To-Home routing at a safe clearing altitude (40 m).
- **Real-Time Telemetry Pipeline**
  - Validates telemetry bounds and NaN checks, maintains a bounded rolling history buffer (up to 1,200 packets), and computes derived metrics (smoothed battery drain rate, RTH energy required, RTH reserve margin, estimated range, energy efficiency).
  - Streams JSON telemetry packets at 10 Hz via WebSockets (`/ws/telemetry`), with REST endpoints for snapshots and history.
- **Hybrid Anomaly Detection & Safety Engine**
  - Unsupervised **Isolation Forest** scoring across 8 telemetry features (voltage, battery percentage, altitude, horizontal speed, vertical speed, total acceleration, GPS HDOP, and RSSI).
  - Deterministic safety rules for battery warnings/exhaustion, uncontrolled descent, airspace ceiling breach, GPS degradation/loss, communication degradation/loss, crosswind/wind shear, and overspeed.
- **Explainable AI Copilot Decision Engine**
  - Synthesizes flight state, navigation events, anomaly reports, and derived RTH energy metrics into prioritized recommendations with engineering rationale and autonomous action execution (e.g., RTH on battery deficit or comms loss, inertial hold on GPS loss, climb-target recovery on uncontrolled descent).
- **Mission Management & Scenario Testing**
  - Includes 3 preset missions (`Alpha Sector Reconnaissance`, `Critical Infrastructure Survey`, `Cross-Airspace Transit`), custom mission creation via API, and completion statistics tracking.
  - Includes 8 interactive scenarios plus individual fault toggles and dynamic obstacle injection directly from the dashboard map.
- **Ground Control Station Dashboard**
  - Dark aerospace-inspired live dashboard served directly by the backend at `http://localhost:8000/` (`backend/static/`), featuring flight overview metrics, interactive tactical radar canvas (click to inject dynamic obstacles), AI Copilot reasoning panel, avionics gauges, rolling SVG telemetry sparklines, flight controls, and scenario/fault triggers.
  - Modular React + TypeScript component source files are also provided under `frontend/src/`.

---

## System Architecture

```text
+-------------------------------------------------------------------+
|               Ground Control Station Dashboard                    |
|   Live HTML/CSS/JS UI served from backend/static/ (port 8000)     |
|   - Tactical Map Canvas (obstacles, routes, trail, click-to-add)  |
|   - AI Copilot Reasoning & Safety Alerts HUD                      |
|   - Avionics Telemetry, Rolling SVG Charts & Flight Controls      |
+-------------------------------+-----------------------------------+
                                |
                     WebSocket  |  REST APIs
                (/ws/telemetry) |  (/api/simulation, /api/missions,
                                |   /api/scenarios, /api/failures,
                                |   /api/obstacles, /api/telemetry)
                                v
+-------------------------------------------------------------------+
|                   aiohttp Backend (backend/app.py)                |
|                       10 Hz Async Tick Loop                       |
|                                                                   |
|  1. DroneSimulator & PhysicsEngine                                |
|     -> Updates kinematics, attitude tilt, GPS, LiPo, RF, wind     |
|  2. RouteManager (GridMap + AStarPlanner + Obstacle)              |
|     -> Scans horizon, dynamically reroutes, advances waypoints    |
|  3. HybridAnomalyEvaluator                                        |
|     -> IsolationForestAnomalyDetector + SafetyRuleEngine          |
|  4. AICopilotEngine                                               |
|     -> Generates explanations & dispatches autonomous responses   |
|  5. TelemetryProcessor & WebSocketStreamer                        |
|     -> Validates packets, computes derived metrics, broadcasts    |
+-------------------------------------------------------------------+
```

For mathematical formulations and the full REST/WebSocket endpoint reference, see [docs/architecture.md](docs/architecture.md).

---

## Algorithms Used

| Component | Algorithm / Approach | Implementation |
|---|---|---|
| Path Planning | 8-connected **A\*** with Euclidean heuristic, corner-cutting prevention, and line-of-sight string-pulling smoothing | `backend/navigation/astar.py` |
| Collision Checking | Inflated 2D occupancy grid rasterization + continuous circle-segment intersection tests | `backend/navigation/obstacle.py`, `backend/navigation/grid_map.py` |
| Dynamic Avoidance | Lookahead horizon scanning (85 m) triggering on-the-fly A* replanning and route history logging | `backend/navigation/route_manager.py` |
| ML Anomaly Detection | **Isolation Forest** (`scikit-learn`, 30 trees, `contamination=0.03`) trained on 1,500 synthetic nominal 8-feature telemetry samples | `backend/ai/anomaly_detector.py` |
| Safety Monitoring | **Rule-based deterministic safety engine** enforcing hard battery, sink rate, altitude, GPS, RF comms, wind, and airspeed thresholds | `backend/safety/safety_engine.py` |
| Hybrid Synthesis | Combines deterministic rule severity with normalized ML anomaly score (`NORMAL` / `WARNING` / `CRITICAL`) | `backend/ai/anomaly_evaluator.py` |
| Decision Making | Deterministic context-aware **AI Copilot decision engine** with autonomous intervention toggles and explanation generation | `backend/copilot/copilot_engine.py` |

---

## Technologies and Libraries

**Backend & Simulation**
- Python 3.10+ (tested on Python 3.12)
- `aiohttp` (>= 3.9.0) — async HTTP server, REST APIs, and WebSockets
- `numpy` (>= 1.26.0, < 2.0.0) — numerical feature vectors and arrays
- `scipy` (>= 1.12.0) — scientific backend dependency for `scikit-learn`
- `scikit-learn` (>= 1.4.0) — `IsolationForest` anomaly detection

**Live Dashboard (`backend/static/`)**
- HTML5, CSS3, vanilla JavaScript
- HTML5 Canvas for the tactical airspace radar map
- Inline SVG polylines for rolling telemetry sparklines
- Native browser WebSocket API (with HTTP polling fallback)

**React + TypeScript Component Sources (`frontend/src/`)**
- React 18, TypeScript 5.5 (component source files and `package.json` scaffold)

**Testing**
- `pytest` (>= 8.0.0) and `aiohttp.test_utils`

---

## Project Folder Structure

```text
ai-uav-copilot/
├── backend/
│   ├── app.py                      # aiohttp server, 10 Hz loop, REST & WS routes
│   ├── api/                        # Reserved directory for modular route handlers
│   ├── ai/
│   │   ├── __init__.py
│   │   ├── anomaly_detector.py     # Isolation Forest anomaly scoring model
│   │   └── anomaly_evaluator.py    # Hybrid ML + rule-based severity synthesis
│   ├── copilot/
│   │   ├── __init__.py
│   │   └── copilot_engine.py       # Explainable decision & intervention engine
│   ├── missions/
│   │   ├── __init__.py
│   │   └── mission_manager.py      # Preset/custom missions & completion stats
│   ├── navigation/
│   │   ├── __init__.py
│   │   ├── astar.py                # A* pathfinder with line-of-sight smoothing
│   │   ├── grid_map.py             # 2D occupancy grid & ray casting
│   │   ├── obstacle.py             # Obstacle geometry & segment intersections
│   │   └── route_manager.py        # Waypoints, dynamic avoidance, and RTH
│   ├── safety/
│   │   ├── __init__.py
│   │   └── safety_engine.py        # Deterministic aeronautical safety rules
│   ├── scenarios/
│   │   ├── __init__.py
│   │   └── scenario_manager.py     # 8 operational/failure flight scenarios
│   ├── simulation/
│   │   ├── __init__.py
│   │   ├── drone_state.py          # UAV state dataclass & enums
│   │   ├── drone_simulator.py      # Flight lifecycle & fault injection controller
│   │   └── physics_engine.py       # Kinematics, tilt, wind, LiPo, GPS projection
│   ├── static/
│   │   ├── index.html              # Live Ground Control Station dashboard
│   │   ├── styles.css              # Dark aerospace theme styles
│   │   └── app.js                  # WebSocket client, canvas map & SVG charts
│   └── telemetry/
│       ├── __init__.py
│       ├── telemetry_packet.py     # Standardized telemetry packet dataclass
│       ├── telemetry_processor.py  # Validation, derived metrics, ring buffer
│       └── telemetry_streamer.py   # Async WebSocket client broadcaster
├── config/
│   ├── __init__.py
│   └── simulation_config.py        # Frozen dataclasses for limits & defaults
├── docs/
│   └── architecture.md             # Mathematical models & API reference
├── frontend/
│   ├── package.json                # React/TypeScript package manifest
│   └── src/                        # React + TypeScript component source files
│       ├── App.tsx
│       ├── charts/TelemetryCharts.tsx
│       ├── components/             # AICopilotPanel, FlightControls, etc.
│       ├── dashboard/Dashboard.tsx
│       ├── map/TacticalMap.tsx
│       ├── services/               # REST & WebSocket service clients
│       └── types/telemetry.ts
├── tests/
│   ├── test_anomaly_safety.py      # ML Isolation Forest & safety rule tests
│   ├── test_api_scenarios.py       # REST API & scenario loading tests
│   ├── test_copilot.py             # Copilot decision & intervention tests
│   ├── test_navigation.py          # Obstacle, A*, reroute & RTH tests
│   ├── test_scenarios_e2e.py       # Closed-loop tests for all 8 scenarios
│   ├── test_simulation.py          # Kinematics, battery & fault tests
│   └── test_telemetry.py           # Validation, ring buffer & series tests
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Installation Instructions

1. **Clone the repository**
   ```bash
   git clone https://github.com/shaikfarhan6362/AI-UAV-Copilot.git
   cd AI-UAV-Copilot
   ```

2. **Create and activate a virtual environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate   # macOS / Linux
   # venv\Scripts\activate    # Windows
   ```

3. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

---

## Running the Application

### Backend & Live Dashboard

Start the `aiohttp` backend server from the project root:

```bash
PYTHONPATH=. python3 backend/app.py
```

The server listens on `http://localhost:8000` and serves:
- **Live Ground Control Station Dashboard:** `http://localhost:8000/`
- **WebSocket Telemetry Stream:** `ws://localhost:8000/ws/telemetry`
- **REST API Endpoints:** `http://localhost:8000/api/...` (see [docs/architecture.md](docs/architecture.md))

### React + TypeScript Frontend Sources (`frontend/`)

The `frontend/src/` directory contains modular React + TypeScript dashboard components mirroring the live UI. Currently, `frontend/` does not include a Vite config, HTML entry point, `main.tsx`, or installed `node_modules`; to run or build the React version separately, add a Vite configuration (`vite.config.ts`, `tsconfig.json`, `index.html`, and `src/main.tsx`), install `vite` and Tailwind CSS (if desired), and proxy `/api` and `/ws` requests to `http://localhost:8000`.

In the meantime, the fully functional dashboard is ready to use directly at `http://localhost:8000/` via `backend/static/`.

---

## Running Automated Tests

Execute the full test suite from the project root:

```bash
PYTHONPATH=. pytest tests/ -v
```

Previously verified result: **38 passed** across 7 test modules:
- `tests/test_simulation.py` — 8 tests (initial state, takeoff, movement limits, battery drain, low battery, GPS loss, altitude loss, reset)
- `tests/test_navigation.py` — 4 tests (collision checks, A* obstacle avoidance, dynamic rerouting, RTH planning)
- `tests/test_telemetry.py` — 3 tests (processing/validation, ring buffer eviction, time-series extraction)
- `tests/test_anomaly_safety.py` — 5 tests (Isolation Forest scoring, battery/descent/GPS/comms rules, hybrid synthesis)
- `tests/test_copilot.py` — 4 tests (low battery RTH, sink rate recovery, GPS fallback, mission complete)
- `tests/test_api_scenarios.py` — 6 tests (status, scenarios, controls, fault injection, obstacles, missions)
- `tests/test_scenarios_e2e.py` — 8 tests (closed-loop verification of all 8 scenarios)

---

## Available Simulation Scenarios

| # | Scenario ID | Description | Expected System Behavior |
|---|---|---|---|
| 1 | `NORMAL_FLIGHT` | Standard waypoint transit with light wind (2.5 m/s) | Drone follows A* route with `NORMAL` status |
| 2 | `LOW_BATTERY` | Battery initialized at 24% with accelerated drain fault | Detects battery/RTH deficit and initiates autonomous RTH |
| 3 | `GPS_FAILURE` | Total GNSS lock loss (0 satellites, invalid HDOP) | Flags `CRITICAL`, switches to `HOLD` inertial fallback |
| 4 | `ALTITUDE_ANOMALY` | Uncommanded sink rate fault (-4.2 m/s) | Flags `UNCONTROLLED_DESCENT_RATE` and commands recovery climb target |
| 5 | `OBSTACLE_DETECTION` | Dynamic obstacle placed on active corridor at `(120, 85)` | Senses obstacle within 85 m and performs autonomous A* reroute |
| 6 | `HIGH_WIND` | 16.5 m/s crosswind with gust turbulence | Flags crosswind warning and recommends drift compensation |
| 7 | `COMMUNICATION_LOSS` | RF link dropped (-115 dBm, 100% packet loss) | Engages autonomous failsafe RTH |
| 8 | `MULTIPLE_SIMULTANEOUS_FAILURES` | Low battery (22%) + 15 m/s wind + dynamic obstacle | Flags compound alerts and prioritizes safe RTH |

---

## Screenshots

> Screenshots have not been captured yet. Add images under `docs/screenshots/` and update the links below.

- **Main Dashboard Overview:** `<!-- ![Dashboard Overview](docs/screenshots/dashboard-overview.png) -->` *(placeholder)*
- **Dynamic Obstacle Rerouting (Tactical Map):** `<!-- ![Dynamic Obstacle Rerouting](docs/screenshots/obstacle-reroute.png) -->` *(placeholder)*
- **AI Copilot Low Battery RTH Alert:** `<!-- ![Low Battery RTH](docs/screenshots/low-battery-rth.png) -->` *(placeholder)*

---

## Current Limitations and Future Improvements

### Current Limitations
- **Simplified Flight Dynamics:** Uses 3D point-mass kinematics with acceleration-derived roll/pitch tilt rather than full quaternion rigid-body 6-DOF dynamics or motor-level PID loops.
- **2.5D Navigation:** Path planning runs on a 2D occupancy grid (10 m cells) with cylindrical obstacle bounds rather than full 3D volumetric planning.
- **Synthetic ML Training Data:** The Isolation Forest model is trained on synthetic uniform nominal samples at startup rather than real recorded flight logs.
- **Static Dashboard vs. React Scaffold:** The runnable web UI is served from `backend/static/` (vanilla JS, Canvas, inline SVG). The React + TypeScript components in `frontend/src/` are not yet wired to a build toolchain (`vite.config.ts`, `tsconfig.json`, `index.html`, `Recharts`/`Leaflet`/`Tailwind`).
- **In-Memory Telemetry:** Telemetry history is kept in a bounded in-memory ring buffer (1,200 packets) and is not persisted to a database.
- **No Built-in Auth / Persistence:** Intended strictly for local simulation and educational use.
- **Single-UAV Simulation:** Supports one simulated aircraft at a time; `backend/api/` is currently an empty placeholder directory while routes live in `backend/app.py`.

### Future Improvements
- Complete the Vite + TypeScript + Tailwind CSS setup for `frontend/` with interactive charting and map layers.
- Upgrade physics to a full 6-DOF rigid-body model with quaternion attitude control and wind-tunnel drag parameters.
- Extend navigation to full 3D path planning (e.g., 3D A* / RRT* / Octree) and moving dynamic obstacles with predictive collision cones.
- Train and persist anomaly detection models on real or realistic logged flight datasets (e.g., PX4/ArduPilot logs) with online evaluation.
- Add persistent mission/telemetry storage (SQLite or PostgreSQL) and post-flight replay/export tools.
- Modularize REST/WebSocket route handlers into `backend/api/` and migrate `app["copilot_app"]` to `web.AppKey` to eliminate `aiohttp` deprecation warnings.
- Integrate optional MAVLink / SITL connectors and natural-language explanation wrappers (strictly subordinate to the deterministic safety engine).
