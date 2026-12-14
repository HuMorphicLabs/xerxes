import { useState } from "react";
import { useStudioStore } from "@/stores/studioStore";

type DockTab = "logs" | "events" | "telemetry";

export function BottomDock() {
  const [tab, setTab] = useState<DockTab>("logs");
  const logs = useStudioStore((s) => s.logs);
  const events = useStudioStore((s) => s.events);
  const imu = useStudioStore((s) => s.imu);
  const telemetrySequence = useStudioStore((s) => s.telemetrySequence);

  return (
    <section className="h-52 bg-surface border-t border-borderSubtle flex flex-col shrink-0">
      <div className="h-9 px-3 border-b border-borderSubtle flex items-center gap-2 text-xs">
        {(
          [
            ["logs", `Live Logs (${logs.length})`],
            ["events", `Event History (${events.length})`],
            ["telemetry", "Telemetry Summary"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`px-2.5 py-1 rounded font-medium ${
              tab === id
                ? "bg-elevated text-accent border border-borderSubtle"
                : "text-textSecondary hover:text-textPrimary"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-3 font-mono text-xs">
        {tab === "logs" && (
          <div className="space-y-1">
            {logs.length === 0 ? (
              <div className="text-textMuted">No live log entries received yet.</div>
            ) : (
              logs
                .slice()
                .reverse()
                .map((log) => (
                  <div key={`${log.sequence}-${log.timestamp_utc}`} className="flex gap-2">
                    <span className="text-textMuted shrink-0">{log.timestamp_utc.slice(11, 23)}</span>
                    <span className="text-accent shrink-0">[{log.level}]</span>
                    <span className="text-textSecondary shrink-0">{log.logger}</span>
                    <span className="text-textPrimary truncate">{log.event}</span>
                  </div>
                ))
            )}
          </div>
        )}

        {tab === "events" && (
          <div className="space-y-1">
            {events.length === 0 ? (
              <div className="text-textMuted">No safety or runtime events yet.</div>
            ) : (
              events
                .slice()
                .reverse()
                .map((ev) => (
                  <div key={`${ev.sequence}-${ev.timestamp_utc}`} className="flex gap-2">
                    <span className="text-textMuted shrink-0">#{ev.sequence}</span>
                    <span className="text-warning shrink-0">{ev.category}</span>
                    <span className="text-textPrimary">{ev.message}</span>
                  </div>
                ))
            )}
          </div>
        )}

        {tab === "telemetry" && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 tabular-nums">
            <div className="p-2.5 rounded bg-elevated border border-borderSubtle">
              <div className="text-textMuted">Telemetry Frame</div>
              <div className="text-textPrimary text-sm mt-1">#{telemetrySequence}</div>
            </div>
            <div className="p-2.5 rounded bg-elevated border border-borderSubtle">
              <div className="text-textMuted">IMU Roll / Pitch</div>
              <div className="text-textPrimary text-sm mt-1">
                {imu?.available && imu.roll_deg !== null && imu.pitch_deg !== null
                  ? `${imu.roll_deg.toFixed(2)}° / ${imu.pitch_deg.toFixed(2)}°`
                  : "Unavailable"}
              </div>
            </div>
            <div className="p-2.5 rounded bg-elevated border border-borderSubtle">
              <div className="text-textMuted">IMU Source</div>
              <div className="text-warning text-sm mt-1">
                {imu?.simulated ? "Simulated" : "Hardware"}
              </div>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
