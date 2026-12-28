import React from "react";
import { CopilotSummary, AnomalyReport } from "../types/telemetry";

interface Props {
  copilot: CopilotSummary;
  anomaly: AnomalyReport;
}

export const AICopilotPanel: React.FC<Props> = ({ copilot, anomaly }) => {
  const getAssessmentBadge = (assessment: string) => {
    switch (assessment) {
      case "NOMINAL_FLIGHT":
      case "MISSION_ACCOMPLISHED":
        return "bg-emerald-950/80 text-emerald-300 border-emerald-500/50";
      case "BATTERY_DEFICIT":
      case "ADVERSE_WEATHER":
        return "bg-amber-950/80 text-amber-300 border-amber-500/50";
      case "CRITICAL_ALTITUDE_LOSS":
      case "GPS_DENIED_ENVIRONMENT":
      case "COMMS_LOST_FAILSAFE":
        return "bg-red-950/80 text-red-300 border-red-500/50 animate-pulse";
      default:
        return "bg-slate-800 text-slate-300 border-slate-700";
    }
  };

  return (
    <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-4 backdrop-blur-md flex flex-col h-full">
      <div className="flex items-center justify-between mb-3 border-b border-slate-800 pb-2">
        <h2 className="text-sm font-semibold tracking-wider text-cyan-400 uppercase flex items-center gap-2">
          <span className="text-base">🤖</span> AI Copilot Decision Core
        </h2>
        <span className={`px-2.5 py-0.5 rounded text-xs font-mono font-bold border ${getAssessmentBadge(copilot.assessment)}`}>
          {copilot.assessment}
        </span>
      </div>

      {/* ML Outlier Status Bar */}
      <div className="bg-slate-950/80 p-2.5 rounded border border-slate-800 mb-3 flex items-center justify-between text-xs font-mono">
        <span className="text-slate-400">ISOLATION FOREST ANOMALY SCORE:</span>
        <div className="flex items-center gap-2">
          <div className="w-24 h-2 bg-slate-800 rounded-full overflow-hidden">
            <div
              className={`h-full ${
                anomaly.ml_anomaly_score > 0.6 ? "bg-red-500" : anomaly.ml_anomaly_score > 0.35 ? "bg-amber-400" : "bg-emerald-400"
              }`}
              style={{ width: `${Math.min(100, anomaly.ml_anomaly_score * 100)}%` }}
            />
          </div>
          <span className="font-bold text-slate-200">{(anomaly.ml_anomaly_score * 100).toFixed(0)}%</span>
        </div>
      </div>

      {/* Active Recommendations & Reasoning */}
      <div className="flex-1 overflow-y-auto space-y-2 mb-3 max-h-72 pr-1">
        {copilot.active_recommendations.length === 0 ? (
          <div className="text-center py-6 text-slate-500 font-mono text-xs">
            ✓ All telemetry and navigation parameters within nominal envelopes. No interventions required.
          </div>
        ) : (
          copilot.active_recommendations.map((rec, i) => (
            <div
              key={rec.decision_id || i}
              className={`p-3 rounded border text-xs font-mono ${
                rec.urgency === "CRITICAL"
                  ? "bg-red-950/40 border-red-800/80 text-red-200"
                  : rec.urgency === "HIGH"
                  ? "bg-amber-950/40 border-amber-800/80 text-amber-200"
                  : "bg-slate-950/80 border-slate-800 text-slate-200"
              }`}
            >
              <div className="flex justify-between items-center mb-1 font-bold">
                <span className="text-cyan-300">{rec.title}</span>
                <span className="text-[10px] uppercase px-1.5 py-0.2 rounded bg-slate-900 border border-slate-700">
                  {rec.urgency}
                </span>
              </div>
              <p className="text-slate-300 text-[11px] mb-2 leading-relaxed">
                <span className="text-slate-500 block mb-0.5">ENGINEERING RATIONALE:</span>
                {rec.explanation}
              </p>
              <div className="p-2 rounded bg-slate-900/90 border border-slate-800 text-[11px] text-emerald-400">
                <span className="text-slate-400 block mb-0.5 font-bold">RECOMMENDED ACTION:</span>
                {rec.recommended_action}
                {rec.executed && (
                  <span className="ml-2 px-1.5 py-0.2 bg-emerald-950 border border-emerald-600 rounded text-[9px] text-emerald-300">
                    [AUTONOMOUSLY ENGAGED]
                  </span>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {/* Safety Alert List */}
      {anomaly.alerts.length > 0 && (
        <div className="pt-2 border-t border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase font-mono block mb-1.5">
            Active Safety Alerts ({anomaly.alerts.length})
          </span>
          <div className="space-y-1 max-h-24 overflow-y-auto font-mono text-[10px]">
            {anomaly.alerts.map((a, idx) => (
              <div key={idx} className="flex justify-between p-1 rounded bg-slate-950 border border-slate-850">
                <span className={a.severity === "CRITICAL" ? "text-red-400 font-bold" : "text-amber-400 font-bold"}>
                  [{a.severity}] {a.condition}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
