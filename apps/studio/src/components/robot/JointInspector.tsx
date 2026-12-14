import { useStudioStore } from "@/stores/studioStore";

export function JointInspector() {
  const joints = useStudioStore((s) => s.joints);
  const selectedJointName = useStudioStore((s) => s.selectedJointName);
  const joint = joints.find((j) => j.name === selectedJointName) ?? joints[0];

  return (
    <aside className="w-80 bg-surface border-l border-borderSubtle p-4 hidden xl:flex flex-col gap-4 shrink-0 overflow-y-auto">
      <div>
        <h2 className="text-xs font-semibold uppercase tracking-wider text-textSecondary">
          Joint Inspector
        </h2>
        <p className="text-xs text-textMuted mt-0.5">
          Commanded vs measured vs estimated feedback
        </p>
      </div>

      {!joint ? (
        <div className="p-3 rounded bg-elevated border border-borderSubtle text-xs text-textMuted">
          Waiting for 22-DOF telemetry stream...
        </div>
      ) : (
        <div className="space-y-3 text-xs">
          <div className="p-3 rounded bg-elevated border border-borderSubtle">
            <div className="font-mono font-semibold text-sm text-textPrimary">{joint.name}</div>
            <div className="text-textSecondary mt-1">
              Group: <span className="font-mono">{joint.group}</span> · Index #{joint.index} · Axis:{" "}
              <span className="font-mono">{joint.axis}</span>
            </div>
          </div>

          <dl className="space-y-2 p-3 rounded bg-elevated border border-borderSubtle tabular-nums">
            <div className="flex justify-between">
              <dt className="text-textSecondary">Commanded</dt>
              <dd className="font-mono text-textPrimary">
                {joint.commanded_deg !== null ? `${joint.commanded_deg.toFixed(2)}°` : "—"}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-textSecondary">Measured (Sensor)</dt>
              <dd className="font-mono text-warning">
                {joint.feedback_available && joint.measured_deg !== null
                  ? `${joint.measured_deg.toFixed(2)}°`
                  : "Unavailable"}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-textSecondary">
                Estimated {joint.simulated ? "(Simulated)" : ""}
              </dt>
              <dd className="font-mono text-accent">
                {joint.estimated_deg !== null ? `${joint.estimated_deg.toFixed(2)}°` : "—"}
              </dd>
            </div>
          </dl>

          <dl className="space-y-2 p-3 rounded bg-elevated border border-borderSubtle">
            <div className="flex justify-between">
              <dt className="text-textSecondary">Servo Channel</dt>
              <dd className="font-mono text-textPrimary">
                {joint.servo_channel !== null ? `CH ${joint.servo_channel}` : "Unassigned"}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-textSecondary">Mechanical Limits</dt>
              <dd className="font-mono text-textPrimary">
                {joint.limits_deg ? `${joint.limits_deg[0]}° .. ${joint.limits_deg[1]}°` : "Uncalibrated"}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-textSecondary">Calibration</dt>
              <dd className={joint.calibrated ? "text-healthy font-medium" : "text-warning font-medium"}>
                {joint.calibrated ? "Verified" : "Uncalibrated"}
              </dd>
            </div>
          </dl>
        </div>
      )}
    </aside>
  );
}
