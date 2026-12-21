import { useSerial } from "@/components/controls/useSerial";
import { Link } from "react-router-dom";
import {
  Moon,
  OctagonAlert,
  ShieldCheck,
  ShieldOff,
  Sun,
  Wifi,
  WifiOff,
} from "lucide-react";
import { useState } from "react";
import { useStudioStore } from "@/stores/studioStore";
import { postSafetyAction } from "@/transport/client";

export function TopBar() {
  const serial = useSerial();
  const theme = useStudioStore((s) => s.theme);
  const toggleTheme = useStudioStore((s) => s.toggleTheme);
  const connectionStatus = useStudioStore((s) => s.connectionStatus);
  const latencyMs = useStudioStore((s) => s.latencyMs);
  const profile = useStudioStore((s) => s.profile);
  const backend = useStudioStore((s) => s.backend);
  const robotState = useStudioStore((s) => s.robotState);
  const armed = useStudioStore((s) => s.armed);
  const simulated = useStudioStore((s) => s.simulated);
  const calibrated = useStudioStore((s) => s.calibrated);
  const [busy, setBusy] = useState(false);

  const handleArmToggle = async () => {
    setBusy(true);
    try {
      await postSafetyAction(armed ? "disarm" : "arm");
    } catch (err) {
      console.error(err);
    } finally {
      setBusy(false);
    }
  };

  const handleStop = async () => {
    setBusy(true);
    try {
      await postSafetyAction("stop");
    } catch (err) {
      console.error(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <header className="h-12 bg-surface border-b border-borderSubtle px-4 flex items-center justify-between gap-3 shrink-0">
      <div className="flex items-center gap-3 min-w-0">
        <span className="font-semibold tracking-wider text-sm text-textPrimary">
          XERXES STUDIO
        </span>
        <span className="px-2 py-0.5 rounded text-xs font-mono bg-elevated border border-borderSubtle text-accent uppercase">
          {profile}
        </span>
        <span className="hidden md:inline text-xs font-mono text-textSecondary">
          HAL: {backend}
        </span>
        {simulated && (
          <span className="px-2 py-0.5 rounded text-xs font-medium bg-warning/15 text-warning border border-warning/40">
            SIMULATED TELEMETRY
          </span>
        )}
      </div>

      <div className="flex items-center gap-2.5">
        <Link
          to="/connection"
          className="flex items-center gap-1.5 text-xs"
          title={
            "Dashboard server · " +
            connectionStatus +
            (latencyMs === null ? "" : " · " + latencyMs + " ms")
          }
          aria-live="polite"
        >
          {serial.open ? (
            <Wifi className="w-3.5 h-3.5 text-healthy" />
          ) : (
            <WifiOff className="w-3.5 h-3.5 text-warning" />
          )}
          <span>{serial.label}</span>
        </Link>

        <div
          className={`px-2.5 py-1 rounded text-xs font-mono font-semibold border ${
            robotState === "FAULT"
              ? "bg-critical/15 text-critical border-critical/50"
              : armed
                ? "bg-warning/15 text-warning border-warning/50"
                : "bg-elevated text-accent border-borderSubtle"
          }`}
          aria-live="polite"
        >
          {robotState}
        </div>

        <button
          type="button"
          onClick={handleArmToggle}
          title={
            armed
              ? "Disarm"
              : "Connect the LSC and verify calibration before arming"
          }
          disabled={
            busy ||
            connectionStatus !== "connected" ||
            (!armed && !serial.open) ||
            (!armed &&
              (simulated ||
                backend !== "lsc24" ||
                robotState !== "DISARMED" ||
                !calibrated))
          }
          className="px-2.5 py-1 rounded text-xs font-medium bg-elevated hover:bg-borderSubtle border border-borderSubtle disabled:opacity-50 flex items-center gap-1.5"
        >
          {armed ? (
            <>
              <ShieldOff className="w-3.5 h-3.5 text-warning" />
              Disarm
            </>
          ) : (
            <>
              <ShieldCheck className="w-3.5 h-3.5 text-accent" />
              Arm
            </>
          )}
        </button>

        <button
          type="button"
          onClick={handleStop}
          className="px-3 py-1 rounded text-xs font-bold bg-critical text-white hover:bg-red-600 flex items-center gap-1.5 shadow-sm"
        >
          <OctagonAlert className="w-3.5 h-3.5" />
          STOP
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label="Toggle color theme"
          className="p-1.5 rounded bg-elevated border border-borderSubtle text-textSecondary hover:text-textPrimary"
        >
          {theme === "dark" ? (
            <Sun className="w-4 h-4" />
          ) : (
            <Moon className="w-4 h-4" />
          )}
        </button>
      </div>
    </header>
  );
}
