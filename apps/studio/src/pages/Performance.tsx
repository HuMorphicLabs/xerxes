import { useEffect, useState } from "react";
import { useStudioStore } from "@/stores/studioStore";
import "./studio.css";
export function Performance() {
  const [hidden, toggle] = useState<number[]>([]);
  const [history, setHistory] = useState<number[][]>([]);
  const simulated = useStudioStore((s) => s.simulated);
  useEffect(() => {
    setHistory([]);
    let last = -1;
    const id = setInterval(() => {
      const { imu, telemetrySequence } = useStudioStore.getState();
      if (!imu?.available || telemetrySequence === last) return;
      last = telemetrySequence;
      const row = [imu.roll_deg, imu.pitch_deg, imu.yaw_deg];
      if (row.every((v) => typeof v === "number"))
        setHistory((h) => [...h.slice(-149), row as number[]]);
    }, 50);
    return () => clearInterval(id);
  }, [simulated]);
  const scale = Math.max(
    1,
    ...history
      .flatMap((row) => row.filter((_, i) => !hidden.includes(i)))
      .map(Math.abs),
  );
  return (
    <div className="workbench">
      <header>
        <h1>Performance targets</h1>
      </header>
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
        {[
          ["3D viewport", "60 FPS"],
          ["Joint visualization", "20 Hz"],
          ["IMU acquisition", "200 Hz"],
          ["Diagnostics", "1 Hz"],
        ].map(([label, value]) => (
          <div className="panel" key={label}>
            {label}
            <strong className="block text-blue-400 text-2xl">{value}</strong>
          </div>
        ))}
      </div>
      <div className="panel">
        <h2>
          {simulated ? "Simulated" : "Live"} IMU · ±{scale.toFixed(1)}°
        </h2>
        {history.length ? (
          <svg width="100%" viewBox="0 0 750 170">
            {Array.from({ length: 9 }, (_, i) => (
              <path
                key={i}
                d={"M0 " + (5 + i * 20) + "h750"}
                stroke="var(--line)"
              />
            ))}
            {["#559aff", "#29d6c3", "#ffbf42"].map((c, i) => (
              <polyline
                key={c}
                fill="none"
                opacity={hidden.includes(i) ? 0 : 1}
                stroke={c}
                strokeWidth={2}
                points={history
                  .map((row, j) =>
                    [
                      (150 - history.length + j) * 5,
                      85 - (80 * row[i]!) / scale,
                    ].join(","),
                  )
                  .join(" ")}
              />
            ))}
          </svg>
        ) : (
          <p>Waiting for orientation samples</p>
        )}
        <div className="flex flex-wrap gap-2 justify-end axes">
          {["Roll", "Pitch", "Yaw"].map((label, i) => (
            <button
              aria-pressed={!hidden.includes(i)}
              onClick={() =>
                toggle(
                  hidden.includes(i)
                    ? hidden.filter((id) => id !== i)
                    : [...hidden, i],
                )
              }
              key={label}
              style={{ color: ["#559aff", "#29d6c3", "#ffbf42"][i] }}
            >
              {label} {history[history.length - 1]?.[i]?.toFixed(1)}°
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
