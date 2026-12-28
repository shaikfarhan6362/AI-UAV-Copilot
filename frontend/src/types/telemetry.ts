export interface DroneTelemetry {
  x: number;
  y: number;
  z: number;
  latitude: number;
  longitude: number;
  vx: number;
  vy: number;
  vz: number;
  ax: number;
  ay: number;
  az: number;
  horizontal_speed: number;
  total_speed: number;
  heading_deg: number;
  pitch_deg: number;
  roll_deg: number;
  battery_percentage: number;
  battery_voltage: number;
  battery_current_a: number;
  battery_consumed_mah: number;
  power_consumption_w: number;
  estimated_flight_time_remaining_s: number;
  gps_status: "FIX_3D" | "FIX_2D" | "NO_FIX";
  gps_satellites: number;
  gps_hdop: number;
  gps_signal_strength_pct: number;
  comm_rssi_dbm: number;
  comm_connected: boolean;
  comm_packet_loss_pct: number;
  flight_mode: string;
  current_mission_id: string | null;
  current_waypoint_index: number;
  total_waypoints: number;
  home_x: number;
  home_y: number;
  home_z: number;
  target_x: number;
  target_y: number;
  target_z: number;
  distance_to_home: number;
  distance_to_target: number;
  wind_speed_ms: number;
  wind_direction_deg: number;
  active_failures: string[];
  total_flight_time_s: number;
  total_distance_traveled_m: number;
  timestamp: number;
}

export interface ObstacleData {
  id: string;
  x: number;
  y: number;
  z_min: number;
  z_max: number;
  shape: "CIRCLE" | "RECTANGLE";
  radius: number;
  effective_radius: number;
  safety_buffer: number;
  is_dynamic: boolean;
}

export interface NavigationSummary {
  original_route: [number, number, number][];
  active_route: [number, number, number][];
  flight_trail: [number, number, number][];
  current_wp_index: number;
  total_waypoints: number;
  is_mission_active: boolean;
  is_mission_complete: boolean;
  obstacles: ObstacleData[];
  reroute_count: number;
  latest_reroute: any | null;
}

export interface CopilotRecommendation {
  decision_id: string;
  action_type: string;
  urgency: "INFO" | "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  title: string;
  explanation: string;
  recommended_action: string;
  auto_executable: boolean;
  executed: boolean;
  timestamp: number;
}

export interface CopilotSummary {
  assessment: string;
  autonomous_intervention_active: boolean;
  active_recommendations: CopilotRecommendation[];
  decision_history: CopilotRecommendation[];
  recommendation_count: number;
}

export interface AnomalyAlert {
  condition: string;
  severity: "NORMAL" | "WARNING" | "CRITICAL";
  telemetry_snapshot: Record<str, any>;
  explanation: string;
  recommended_response: string;
}

export interface AnomalyReport {
  severity: "NORMAL" | "WARNING" | "CRITICAL";
  system_healthy: boolean;
  ml_anomaly_detected: boolean;
  ml_anomaly_score: number;
  alerts: AnomalyAlert[];
  alert_count: number;
  critical_count: number;
  warning_count: number;
}

export interface DerivedMetrics {
  is_valid: boolean;
  drain_rate_pct_min: number;
  time_to_rth_s: number;
  pct_needed_to_rth: number;
  rth_reserve_margin_pct: number;
  estimated_range_km: number;
  energy_efficiency_wh_km: number;
}

export interface TelemetryPacket {
  sequence_id: number;
  timestamp: number;
  drone: DroneTelemetry;
  navigation: NavigationSummary;
  copilot: CopilotSummary;
  anomaly: AnomalyReport;
  derived_metrics: DerivedMetrics;
}
