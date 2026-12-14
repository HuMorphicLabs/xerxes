import { useStudioStore } from "@/stores/studioStore";

export function OverviewPage() {
  const joints = useStudioStore((s) => s.joints);
  const selectedJointName = useStudioStore((s) => s.selectedJointName);
  const selectJoint = useStudioStore((s) => s.selectJoint);
  const simulated = useStudioStore((s) => s.simulated);
  const calibrated = useStudioStore((s) => s.calibrated);
  const robotState = useStudioStore((s) => s.robotState);

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="p-3.5 rounded bg-surface border border-borderSubtle">
          <div className="text-xs text-textSecondary">Safety &amp; Control State</div>
          <div className="text-lg font-mono font-semibold text-accent mt-1">{robotState}</div>
          <div className="text-xs text-textMuted mt-1">
            Physical actuators disabled until calibrated and armed
          </div>
        </div>
        <div className="p-3.5 rounded bg-surface border border-borderSubtle">
          <div className="text-xs text-textSecondary">Telemetry Integrity</div>
          <div className="text-lg font-mono font-semibold text-warning mt-1">
            {simulated ? "Synthetic (Mock)" : "Hardware"}
          </div>
          <div className="text-xs text-textMuted mt-1">
            External joint feedback: Unavailable (commanded / estimated shown)
          </div>
        </div>
        <div className="p-3.5 rounded bg-surface border border-borderSubtle">
          <div className="text-xs text-textSecondary">22-DOF Calibration</div>
          <div className="text-lg font-mono font-semibold text-warning mt-1">
            {calibrated ? "Verified" : "Uncalibrated"}
          </div>
          <div className="text-xs text-textMuted mt-1">
            {joints.length} / 22 joints active in topology
          </div>
        </div>
      </div>

      <div className="p-4 rounded bg-surface border border-borderSubtle">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h1 className="text-sm font-semibold text-textPrimary">
              3D Robot Viewport &amp; 22-DOF Joint Matrix
            </h1>
            <p className="text-xs text-textMuted">
              Select a joint row to inspect commanded, measured, and estimated values.
            </p>
          </div>
          <span className="text-xs font-mono px-2 py-1 rounded bg-elevated border border-borderSubtle text-textSecondary">
            Three.js / URDF Viewport scheduled for Phase 2
          </span>
        </div>

        {joints.length === 0 ? (
          <div className="p-6 rounded bg-elevated border border-borderSubtle text-center text-xs text-textMuted">
            Connect backend runtime (`uv run xerxes start --profile mock`) to stream 22-DOF telemetry.
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 tabular-nums">
            {joints.map((joint) => {
              const selected = joint.name === selectedJointName;
              return (
                <button
                  key={joint.name}
                  type="button"
                  onClick={() => selectJoint(joint.name)}
                  className={`text-left p-2.5 rounded border transition-colors ${
                    selected
                      ? "bg-elevated border-accent"
                      : "bg-canvas border-borderSubtle hover:border-textMuted"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-medium text-textPrimary truncate">
                      {joint.name}
                    </span>
                    <span className="text-[11px] font-mono text-textMuted">{joint.group}</span>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-[11px] font-mono">
                    <span className="text-textSecondary">
                      Est: {joint.estimated_deg !== null ? `${joint.estimated_deg.toFixed(1)}°` : "—"}
                    </span>
                    <span className="text-warning">
                      Meas: {joint.feedback_available && joint.measured_deg !== null ? `${joint.measured_deg.toFixed(1)}°` : "N/A"}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
