# AI UAV COPILOT - ARCHITECTURAL SPECIFICATION & MATHEMATICAL FOUNDATIONS

## 1. Flight Dynamics & Mathematical Models

### 1.1 Quadrotor Kinematic State
The UAV's spatial state is represented in a local tangent frame:
$$\mathbf{x} = [x, y, z]^T \in \mathbb{R}^3, \quad \mathbf{v} = [v_x, v_y, v_z]^T \in \mathbb{R}^3, \quad \mathbf{a} = [a_x, a_y, a_z]^T \in \mathbb{R}^3$$

Heading orientation $\psi$ (aeronautical convention where $0^\circ = \text{North}$ along $+Y$, $90^\circ = \text{East}$ along $+X$):
$$\psi = \operatorname{atan2}(v_x, v_y)$$

Pitch ($\theta$) and roll ($\phi$) angles are derived from the inertial horizontal acceleration vector:
$$\theta = -\operatorname{atan2}(a_y, g), \quad \phi = \operatorname{atan2}(a_x, g)$$

### 1.2 Electrochemical Battery Consumption Model
The drone utilizes a 4-cell Lithium Polymer (4S LiPo) battery ($5000\,\text{mAh}$, nominal $14.8\,\text{V}$, cut-off $13.0\,\text{V}$).
The instantaneous electrical power $P_{\text{total}}$ consists of:
1. Base avionics and payload power: $P_{\text{idle}} = 25.0\,\text{W}$
2. Induced momentum thrust power:
   $$P_{\text{thrust}} = P_{\text{hover}} \left( \frac{\sqrt{a_x^2 + a_y^2 + (g + a_z)^2}}{g} \right)^{1.5}$$
3. Parasitic aerodynamic drag:
   $$P_{\text{drag}} = \frac{1}{2} \rho C_d A v_{\text{horizontal}}^3$$

Total current draw:
$$I = \frac{P_{\text{total}}}{V_{\text{battery}}}$$

Charge consumption increment:
$$\Delta Q = \frac{I \cdot \Delta t}{3600} \cdot 1000 \, (\text{mAh})$$

---

## 2. Navigation & Obstacle Avoidance

### 2.1 Spatial Discretization & Obstacle Inflation
The airspace is represented by a 2D occupancy grid:
$$\mathcal{G}(x, y) \in \{0, 1\}$$
For any obstacle with center $(c_x, c_y)$, base radius $r_{\text{obs}}$, and safety buffer $r_{\text{buf}} = 15\,\text{m}$, cells within $r_{\text{eff}} = r_{\text{obs}} + r_{\text{buf}}$ are set to 1 (occupied).

### 2.2 A* Heuristic & Smoothness
The pathfinder optimizes the cost function:
$$f(n) = g(n) + h(n)$$
where $g(n)$ is cumulative path cost (with $1.0$ for orthogonal and $\sqrt{2}$ for diagonal transitions), and $h(n)$ is the Euclidean distance heuristic to goal:
$$h(n) = \sqrt{(x_n - x_{\text{goal}})^2 + (y_n - y_{\text{goal}})^2}$$

Raw paths undergo line-of-sight shortcutting: for any sub-segment $(p_i, p_k)$, if the line segment does not intersect any inflated obstacle boundaries, intermediate waypoints $p_{i+1}, \dots, p_{k-1}$ are pruned, producing clean straight-line waypoints.

---

## 3. Hybrid AI Anomaly Detection Architecture

The detector combines unsupervised machine learning with deterministic safety checks:
1. **Unsupervised Outlier Scoring (Isolation Forest)**:
   - 8 features: $[V_{\text{bat}}, \text{SoC}, z, v_h, v_z, \|\mathbf{a}\|, \text{HDOP}, \text{RSSI}]$
   - Scores how many recursive partitions isolate the current telemetry vector relative to nominal distributions.
2. **Deterministic Aerospace Rules**:
   - Hard safety bounds prevent false negatives on safety-critical violations (battery $< 12\%$, sink rate $> 3.5\,\text{m/s}$, GNSS lock loss).
3. **Severity Synthesis**:
   - `CRITICAL`: Immediate safety hazard or system failure.
   - `WARNING`: Parameter approaching flight envelope boundary.
   - `NORMAL`: All metrics within certified operating limits.

---

## 4. API Endpoints Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/status` | Operational status of simulator, speed, client count |
| `POST` | `/api/simulation/start` | Arm and take off to cruise altitude |
| `POST` | `/api/simulation/pause` | Pause simulation time |
| `POST` | `/api/simulation/resume` | Resume simulation time |
| `POST` | `/api/simulation/reset` | Reset drone, obstacles, and missions |
| `POST` | `/api/simulation/speed` | Change speed multiplier ($1\times, 2\times, 5\times, 10\times$) |
| `POST` | `/api/simulation/emergency-stop` | Immediate motor cut |
| `GET` | `/api/telemetry/latest` | Retrieve latest telemetry snapshot |
| `GET` | `/api/telemetry/history` | Retrieve rolling time-series buffer |
| `GET` | `/api/missions` | List preset and active missions |
| `POST` | `/api/missions/create` | Create custom waypoint mission |
| `POST` | `/api/missions/rth` | Command Return-To-Home |
| `GET` | `/api/scenarios` | List 8 available operational scenarios |
| `POST` | `/api/scenarios/load` | Load and execute a scenario |
| `POST` | `/api/failures/inject` | Inject specific failure mode |
| `POST` | `/api/failures/clear` | Clear specific failure mode |
| `POST` | `/api/obstacles/add` | Add dynamic obstacle at coordinates |
| `POST` | `/api/obstacles/clear` | Remove all dynamic obstacles |
| `WS` | `/ws/telemetry` | 10 Hz real-time WebSocket telemetry stream |
