import { useState } from "react";
import { api, useData } from "../features/cognition/api";
import "./neck.css";

const axes = ["neck_left", "neck_right", "neck_yaw"];
type Hardware = {
  channel: number;
  model: string;
  low: number;
  neutral: number;
  high: number;
};
type Draft = {
  state: string;
  revision: number;
  hardware: Record<string, Hardware>;
  samples: Record<
    string,
    { command: number; angle_rad: number; source: string }[]
  >;
  fits: Record<string, unknown>;
  geometry: object;
  positions: Record<string, number>;
};
type Status = {
  record: Draft;
  history: number[];
  safety: string;
  active: boolean;
  simulated: boolean;
};
const rad = Math.PI / 180;
export function Neck() {
  const [open, setOpen] = useState(false);
  return (
    <details
      className="panel neck"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary>Hybrid neck · Calibration wizard</summary>
      {open && <Wizard />}
    </details>
  );
}
function Wizard() {
  const [axis, select] = useState("neck_left"),
    [notice, show] = useState(""),
    [busy, wait] = useState(false),
    [step, setStep] = useState(1);
  const q = useData<Status>("neck/status");
  const s = q.data,
    r = s?.record;
  async function run(op: string, body: object = {}) {
    if (busy) return;
    wait(true);
    try {
      await api("neck/calibration/" + op, "POST", body);
      await q.refetch();
      show("Completed · " + op);
    } catch (e) {
      show(String(e));
    } finally {
      wait(false);
    }
  }
  if (!r || !s)
    return (
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sessionStorage.setItem(
            "xerxes.cognition",
            String(new FormData(e.currentTarget).get("token")),
          );
          void q.refetch();
        }}
      >
        <label>
          Studio admin token
          <input type="password" name="token" required />
        </label>
        <button>Unlock neck wizard</button>
        <p>{q.error?.message}</p>
      </form>
    );
  const h = r.hardware[axis];
  return (
    <>
      <p>
        {r.state} · {s.safety} ·{" "}
        {s.simulated ? "Simulation" : "Hardware locked"} · Feedback unavailable
      </p>
      <p role="status">{notice}</p>
      <fieldset disabled={busy}>
        <button onClick={() => run("abort")}>Abort calibration</button>
        <button onClick={() => run("invalidate")}>Invalidate</button>
        <details open={!s.active}>
          <summary>1 · Verify unloaded actuators</summary>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const fd = new FormData(e.currentTarget);
              const hardware = Object.fromEntries(
                axes.map((a) => [
                  a,
                  Object.fromEntries(
                    ["channel", "model", "low", "neutral", "high"].map((k) => [
                      k,
                      k === "model" ? fd.get(a + k) : Number(fd.get(a + k)),
                    ]),
                  ),
                ]),
              );
              if (
                confirm(
                  "Replace the calibration draft? Saved versions are retained.",
                )
              )
                void run("start", {
                  assembly: fd.get("assembly"),
                  hardware,
                  confirm: true,
                  unloaded: true,
                });
            }}
          >
            <label>
              Assembly ID
              <input required name="assembly" />
            </label>
            {axes.map((a) => (
              <div key={a}>
                <strong>{a}</strong>
                <div className="neckGrid">
                  {(
                    ["channel", "model", "low", "neutral", "high"] as const
                  ).map((k) => (
                    <label key={k}>
                      {k}
                      {["low", "neutral", "high"].includes(k) ? " (µs)" : ""}
                      <input
                        required
                        name={a + k}
                        defaultValue={r.hardware[a]?.[k]}
                        type={k === "model" ? "text" : "number"}
                      />
                    </label>
                  ))}
                </div>
              </div>
            ))}
            <label>
              <input type="checkbox" required /> Channels verified, rods
              disconnected. Authorize simulated jogs only.
            </label>
            <button disabled={!s.simulated}>Start calibration</button>
          </form>
        </details>
        {s.active && h && (
          <>
            <h3>2 · Measure unloaded servos</h3>
            {axes.map((a) => (
              <button
                key={a}
                aria-pressed={a === axis}
                onClick={() => select(a)}
              >
                {a} {r.fits[a] ? "✓" : ""}
              </button>
            ))}
            <p>
              Command {r.positions[axis]} µs · Range {h.low} to {h.high} µs ·
              Neutral {h.neutral} µs
            </p>
            <label>
              Jog step (µs)
              <input
                type="number"
                min={1}
                max={5}
                value={step}
                onChange={(e) => setStep(+e.target.value)}
              />
            </label>
            {[-1, 1].map((d) => (
              <button
                key={d}
                onClick={() =>
                  run("jog", { axis, confirm: true, delta: d * step })
                }
              >
                {d < 0 ? "−" : "+"} Jog
              </button>
            ))}
            <form
              key={axis + r.positions[axis]}
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                void run("sample", {
                  axis,
                  command: Number(f.get("command")),
                  measured_deg: Number(f.get("angle")),
                  source: f.get("source"),
                });
              }}
            >
              <div className="neckGrid">
                <label>
                  Command (µs)
                  <input
                    required
                    type="number"
                    name="command"
                    defaultValue={r.positions[axis]}
                  />
                </label>
                <label>
                  Measured shaft angle (°)
                  <input name="angle" required type="number" step="any" />
                </label>
                <label>
                  Source
                  <select name="source">
                    <option>simulated</option>
                    <option>manual</option>
                  </select>
                </label>
              </div>
              <button>Record sample</button>
            </form>
            <p>
              Record low, neutral and high. Each measurement must be independent
              of the command.
            </p>
            {r.samples[axis]?.map((p) => (
              <p key={p.command}>
                {p.command} µs → {(p.angle_rad / rad).toFixed(2)}° · {p.source}
              </p>
            ))}
            <button onClick={() => run("fit", { axis })}>
              Fit piecewise curve
            </button>
            <button onClick={() => run("fit", { axis, method: "linear" })}>
              Fit linear curve
            </button>
            {axes.every((a) => r.fits[a]) && (
              <>
                <h3>3 · Establish mechanical neutral</h3>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const f = new FormData(e.currentTarget);
                    const angles = (keys: string[]) =>
                      keys.map((k) => Number(f.get(k)) * rad);
                    void run("neutral", {
                      neutral: {
                        horn_offsets_rad: angles(axes),
                        pitch_roll_yaw_rad: angles(["pitch", "roll", "yaw"]),
                        branch: f.get("branch"),
                        frame: f.get("frame"),
                        aligned_without_preload: true,
                      },
                    });
                  }}
                >
                  <div className="neckGrid">
                    {[...axes, "pitch", "roll", "yaw", "branch", "frame"].map(
                      (k) => (
                        <label key={k}>
                          {k}
                          {axes.includes(k) ? " horn offset" : ""}
                          {["branch", "frame"].includes(k) ? "" : " (°)"}
                          <input
                            required
                            name={k}
                            type={
                              ["branch", "frame"].includes(k)
                                ? "text"
                                : "number"
                            }
                            step="any"
                          />
                        </label>
                      ),
                    )}
                  </div>
                  <label>
                    <input required type="checkbox" /> Alignment verified
                    without preload
                  </label>
                  <button>Record neutral</button>
                </form>
                <h3>4 · Geometry and review</h3>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    try {
                      void run("geometry", {
                        geometry: JSON.parse(
                          String(new FormData(e.currentTarget).get("json")),
                        ),
                      });
                    } catch {
                      show("Invalid geometry JSON");
                    }
                  }}
                >
                  <label>
                    Geometry JSON · metres and radians
                    <textarea
                      rows={9}
                      name="json"
                      defaultValue={JSON.stringify(r.geometry, null, 2)}
                    />
                  </label>
                  <button>Save geometry draft</button>
                </form>
                <p>
                  Coordinated tests, geometry fitting and physical workspace
                  validation remain locked.
                </p>
                <button onClick={() => run("validate")}>Validate curves</button>
                <button
                  onClick={() =>
                    confirm("Save a new revision?") &&
                    run("save", { confirm: true })
                  }
                >
                  Save revision
                </button>
              </>
            )}
          </>
        )}
        <h3>Calibration history</h3>
        <a
          download="neck.json"
          href={
            "data:application/json;charset=utf-8," +
            encodeURIComponent(JSON.stringify(r, null, 2))
          }
        >
          Export draft
        </a>
        <label>
          Import as unverified
          <input
            type="file"
            accept=".json"
            onChange={async (e) => {
              const file = e.target.files?.[0];
              if (file && confirm("Replace draft with unverified data?"))
                try {
                  await run("import", {
                    record: JSON.parse(await file.text()),
                    confirm: true,
                  });
                } catch {
                  show("Invalid file");
                }
            }}
          />
        </label>
        {s.history.map((revision) => (
          <button
            key={revision}
            onClick={() =>
              confirm("Restore as unverified?") &&
              run("restore", { revision, confirm: true })
            }
          >
            Restore v{revision}
          </button>
        ))}
      </fieldset>
    </>
  );
}
