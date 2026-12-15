import { useEffect, useState, useRef } from "react";
import { useStudioStore } from "@/stores/studioStore";
import { rootPitch } from "./rig";
import { RobotView } from "./RobotView";
import {
  absolute,
  documentSchema,
  envelope,
  request,
  useCatalog,
  type Motion,
  type Pose,
  type Frame,
  type Catalog,
} from "./motion";
import presets from "./webots.json";
import "./studio.css";

const storage = "xerxes.motions.v1";
const fresh = (): Motion => ({
  name: "Untitled",
  version: 1,
  source: "studio",
  frames: [{ label: "Start", pose: {}, ms: 1200, curve: "linear" }],
});
const webots: Record<string, Motion> = Object.fromEntries(
  Object.entries(presets).map(([name, frames]) => [
    name,
    {
      name,
      version: 1,
      source: "webots",
      frames: frames.map((f) => ({ ...f, curve: "smooth" })),
    },
  ]),
);
function readLibrary(): Motion[] {
  try {
    return documentSchema
      .array()
      .parse(JSON.parse(localStorage.getItem(storage) ?? "[]"));
  } catch {
    return [];
  }
}
export function MotionPage() {
  const { data, error } = useCatalog();
  return data ? (
    <Editor data={data} />
  ) : (
    <p>{error?.message ?? "Loading joints..."}</p>
  );
}
function Editor({ data }: { data: Catalog }) {
  const [library, store] = useState(readLibrary);
  const legacy = localStorage.getItem("xerxes.timeline.v1");
  function loadLegacy() {
    try {
      const old: { targets: Pose; duration_ms: number }[] = JSON.parse(
        legacy ?? "[]",
      );
      const converted = old.map(({ targets, duration_ms }, i) => {
        const pose: Pose = {};
        for (const [name, value] of Object.entries(targets)) {
          const center = data.entries[name]?.angles_deg?.[1];
          if (
            typeof value !== "number" ||
            (center === undefined &&
              !["neck_pitch", "neck_roll"].includes(name))
          )
            throw Error("Unsupported legacy joint: " + name);
          pose[name] = value - (center ?? 0);
        }
        return {
          ms: duration_ms,
          pose,
          curve: "linear" as const,
          label: "Pose " + (i + 1),
        };
      });
      load({ ...fresh(), name: "Recovered timeline", frames: converted });
    } catch (e) {
      status(String(e));
    }
  }
  const [doc, set] = useState<Motion>(fresh);
  const [index, select] = useState(0),
    [msg, status] = useState(""),
    [busy, setBusy] = useState(false);
  const originTime = useRef(0);
  const [time, seek] = useState<number | null>(null),
    [running, run] = useState(false);
  const armed = useStudioStore((s) => s.armed);
  const ready =
    useStudioStore(
      (s) =>
        s.connectionStatus === "connected" &&
        s.backend === "lsc24" &&
        s.calibrated &&
        !s.simulated,
    ) &&
    armed &&
    !data.simulated;
  const sim = doc.source === "webots";
  const frames = doc.frames,
    frame = frames[index]!;
  const total = frames.reduce((s, f) => s + f.ms, 0);
  const names = Object.keys(data.entries).filter(
    (k) => data.entries[k]?.official_id,
  );
  const neckReady = ["neck_left", "neck_right"].every(
    (k) => data.entries[k]?.mix && data.entries[k]?.angles_deg,
  );
  if (neckReady) names.push("neck_pitch", "neck_roll");
  const joints = sim ? Object.keys(presets.Standing[0]!.pose) : names;
  const [joint, choose] = useState("left_shoulder_pitch");
  const key = joints.includes(joint) ? joint : joints[0]!;
  const entry = data.entries[key];
  const [lo, zero, hi] = entry?.angles_deg ?? [-180, 0, 180];
  const offset = frames
    .slice(0, index + 1)
    .reduce((value, f) => f.pose[key] ?? value, 0);
  const start = (i: number) => frames.slice(0, i).reduce((s, f) => s + f.ms, 0);
  const cursor = time ?? start(index + 1);
  const current = Math.max(
    0,
    frames.findIndex((_, i) => start(i + 1) >= cursor),
  );
  const active = frames[current]!;
  const previous: Pose = Object.assign(
    {},
    ...frames.slice(0, current).map((f) => f.pose),
  );
  const view: Pose = { ...previous };
  const t = Math.min(1, Math.max(0, (cursor - start(current)) / active.ms));
  const u = active.curve === "smooth" ? t * t * (3 - 2 * t) : t;
  for (const [k, v] of Object.entries(active.pose)) {
    const from = previous[k] ?? 0;
    view[k] = from + (v - from) * u;
  }
  useEffect(() => {
    if (!running) return;
    const origin = performance.now() - originTime.current;
    let id = 0;
    function tick(now: number) {
      const elapsed = now - origin;
      seek(Math.min(total, elapsed));
      let remaining = elapsed;
      let playing = 0;
      while (playing < frames.length - 1 && remaining > frames[playing]!.ms) {
        remaining -= frames[playing]!.ms;
        playing++;
      }
      select(playing);
      if (elapsed >= total) {
        run(false);
        select(frames.length - 1);
      } else id = requestAnimationFrame(tick);
    }
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [running, total, frames]); // elapsed time is sampled once on resume
  function togglePreview() {
    if (running) {
      scrub(cursor);
      return;
    }
    originTime.current = time === null || cursor >= total ? 0 : cursor;
    seek(originTime.current);
    run(!running);
  }
  function scrub(ms: number) {
    run(false);
    seek(ms);
    select(
      Math.max(
        0,
        frames.findIndex((_, i) => start(i + 1) >= ms),
      ),
    );
  }
  function focus(i: number) {
    run(false);
    seek(null);
    select(i);
  }
  function load(m: Motion) {
    const parsed = documentSchema.parse(m);
    for (const f of parsed.frames) {
      if (parsed.source === "studio") absolute(f.pose, data);
      else if (
        Object.keys(f.pose).some(
          (k) =>
            !Object.prototype.hasOwnProperty.call(presets.Standing[0]!.pose, k),
        )
      )
        throw Error("Unknown Webots joint");
    }
    set(parsed);
    focus(0);
    status("");
  }
  function change(changes: Partial<Frame>) {
    focus(index);
    set({
      ...doc,
      frames: frames.map((f, i) => (i === index ? { ...f, ...changes } : f)),
    });
  }
  function angle(value: number) {
    if (!Number.isFinite(value)) return;
    const pose = {
      ...frame.pose,
      [key]: Math.min(hi - zero, Math.max(lo - zero, value)),
    };
    if (key === "neck_pitch" || key === "neck_roll") {
      const held = Object.assign(
        {},
        ...frames.slice(0, index).map((f) => f.pose),
      );
      pose.neck_pitch ??= held.neck_pitch ?? 0;
      pose.neck_roll ??= held.neck_roll ?? 0;
    }
    change({ pose });
  }
  function save(download = false) {
    try {
      const motion = documentSchema.parse(doc);
      if (download) {
        const link = document.createElement("a");
        link.href = URL.createObjectURL(
          new Blob([JSON.stringify(motion, null, 2)], {
            type: "application/json",
          }),
        );
        link.download = motion.name + ".json";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      } else {
        if (
          library.some((m) => m.name === motion.name) &&
          !confirm("Replace saved motion?")
        )
          return;
        const next = [motion, ...library.filter((m) => m.name !== motion.name)];
        localStorage.setItem(storage, JSON.stringify(next));
        store(next);
        status("Saved in this browser");
      }
    } catch (e) {
      status(String(e));
    }
  }
  async function send(list: Frame[]) {
    try {
      if (sim || !ready || running) return;
      if (
        !confirm(
          "Send " + list.length + " timed frame(s) to the physical robot?",
        )
      )
        return;
      setBusy(true);
      const targets = list.map((f) => ({
        targets: absolute(f.pose, data),
        duration_ms: f.ms,
      }));
      await request("", {
        ...envelope("play"),
        physical: true,
        frames: targets,
      });
      status("Playback complete");
    } catch (e) {
      status(String(e));
    } finally {
      setBusy(false);
    }
  }
  function starter() {
    if (!entry?.angles_deg || sim) return;
    const delta =
      hi - zero >= zero - lo
        ? Math.min(10, (hi - zero) / 4)
        : -Math.min(10, (zero - lo) / 4);
    if (
      frames.some((f) => Object.keys(f.pose).length) &&
      !confirm(
        "Replace this draft with a single-joint exercise? Save first to keep your edits.",
      )
    )
      return;
    load({
      ...fresh(),
      name: key + " practice",
      frames: [0, delta, 0].map((angle, i) => ({
        label: ["Neutral", "Reach", "Return"][i]!,
        pose: { [key]: angle },
        ms: 1500,
        curve: "linear",
      })),
    });
    status(
      "Preview the three frames and check travel before running on hardware.",
    );
  }
  function moveFrame(step: number) {
    const next = [...frames];
    next.splice(index, 1);
    next.splice(index + step, 0, frame);
    set({ ...doc, frames: next });
    focus(index + step);
  }
  const grouped = Array.from(new Set(joints.map((k) => k.split("_")[1]!)));
  return (
    <div className="workbench">
      <header>
        <h1>Motion Studio</h1>
        <input
          aria-label="Motion name"
          value={doc.name}
          onChange={(e) => set({ ...doc, name: e.target.value })}
        />
        <button onClick={() => load(fresh())}>New</button>
        {!sim && (
          <button
            disabled={!entry?.angles_deg || busy || running}
            onClick={starter}
          >
            Single-joint exercise
          </button>
        )}
        {!sim && !ready && (
          <small>
            Preview only · Connect, verify calibration and arm to run on LSC.
          </small>
        )}
        <button className="primary" onClick={() => save()}>
          Save
        </button>
        <label className="file">
          Import
          <input
            hidden
            type="file"
            accept=".json"
            onChange={async (e) => {
              const input = e.currentTarget,
                file = input.files?.[0];
              input.value = "";
              if (file)
                try {
                  load(JSON.parse(await file.text()));
                } catch (e) {
                  status(String(e));
                }
            }}
          />
        </label>
        <button onClick={() => save(true)}>Export</button>
      </header>
      <output>{msg}</output>
      <div className="workspace">
        <aside className="panel library">
          <h2>My motions</h2>
          {legacy && <button onClick={loadLegacy}>Recover old timeline</button>}
          {library.map((m) => (
            <button
              key={m.name}
              onClick={() => {
                try {
                  load(m);
                } catch (e) {
                  status(String(e));
                }
              }}
            >
              {m.name}
            </button>
          ))}
          <h2>Webots actions</h2>
          {Object.values(webots).map((m) => (
            <button
              className={m.name === doc.name ? "primary" : ""}
              key={m.name}
              onClick={() => {
                try {
                  load(m);
                } catch (e) {
                  status(String(e));
                }
              }}
            >
              {m.name}
            </button>
          ))}
        </aside>
        <section className="panel">
          <h2>
            {sim ? "Webots · pose preview only" : "Pose preview · T-pose = 0°"}
          </h2>
          <RobotView
            pose={view}
            webots={sim}
            selected={key}
            choose={(name) => {
              if (joints.includes(name)) {
                choose(name);
                if (time !== null) {
                  run(false);
                  select(current);
                }
              }
            }}
            pitch={
              sim
                ? rootPitch(frames, current - 1) * (1 - u) +
                  rootPitch(frames, current) * u
                : 0
            }
          />
          <div className="transport">
            <button className="primary" onClick={togglePreview}>
              {running ? "Pause 3D" : "Play 3D"}
            </button>
            <input
              aria-label="3D playback position"
              type="range"
              min={0}
              max={total}
              value={cursor}
              onChange={(e) => scrub(+e.target.value)}
            />
            <span>{(cursor / 1000).toFixed(2)} s</span>
          </div>
        </section>
        <aside className="panel properties">
          <h2>Joint properties</h2>
          <select
            value={key}
            aria-label="Joint"
            onChange={(e) => choose(e.target.value)}
          >
            {joints.map((k) => (
              <option key={k} value={k}>
                {k} {k in frame.pose ? "*" : ""}
              </option>
            ))}
          </select>
          <label>
            Angle °{" "}
            <input
              type="number"
              min={lo - zero}
              max={hi - zero}
              aria-label="Angle in degrees"
              key={key + "-" + index + "-" + offset}
              defaultValue={offset}
              onBlur={(e) => {
                const input = e.currentTarget;
                if (input.value !== "") angle(input.valueAsNumber);
                input.value = String(offset);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") e.currentTarget.blur();
              }}
            />
          </label>
          <input
            aria-label="Joint angle"
            type="range"
            min={lo - zero}
            max={hi - zero}
            value={offset}
            onChange={(e) => angle(+e.target.value)}
          />
          <div className="spread">
            <span>
              {entry?.directions?.[0]} {lo - zero}°
            </span>
            <button onClick={() => angle(0)}>0°</button>
            <span>
              +{hi - zero}° {entry?.directions?.[2]}
            </span>
          </div>
          <button
            disabled={sim || !(key in frame.pose)}
            onClick={() => {
              const pose = { ...frame.pose };
              delete pose[key];
              if (key === "neck_roll" || key === "neck_pitch") {
                delete pose.neck_roll;
                delete pose.neck_pitch;
              }
              change({ pose });
            }}
          >
            Remove joint
          </button>
          <label>
            Duration ms
            <input
              type="number"
              min="100"
              max="30000"
              key={index + "-" + frame.ms}
              defaultValue={frame.ms}
              onBlur={(e) => {
                const input = e.currentTarget;
                const ms =
                  input.value === ""
                    ? frame.ms
                    : Math.min(
                        30000,
                        Math.max(100, Math.round(input.valueAsNumber)),
                      );
                input.value = String(ms);
                change({ ms });
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") e.currentTarget.blur();
              }}
            />
          </label>
          <small>
            Mean velocity{" "}
            {((Math.abs(
              offset -
                (Object.assign(
                  {},
                  ...frames.slice(0, index).map((f) => f.pose),
                )[key] ?? 0),
            ) *
              1000) /
              frame.ms) |
              0}
            °/s
          </small>
          <label>
            Preview curve
            <select
              value={frame.curve}
              onChange={(e) =>
                change({ curve: e.target.value as Frame["curve"] })
              }
            >
              <option value="linear">Linear</option>
              <option value="smooth">Smooth</option>
            </select>
          </label>
          {!sim && (
            <>
              <button
                onClick={() =>
                  change({ pose: Object.fromEntries(names.map((k) => [k, 0])) })
                }
              >
                Set T-pose
              </button>
              <button
                disabled={
                  !ready || running || busy || !Object.keys(frame.pose).length
                }
                onClick={() => send([frame])}
              >
                Send frame
              </button>
            </>
          )}
        </aside>
      </div>
      <section className="panel timeline">
        <header>
          <h2>Timeline</h2>
          <button onClick={togglePreview}>
            {running ? "Pause" : "Play preview"}
          </button>
          <button
            onClick={() => {
              scrub(0);
            }}
          >
            Rewind
          </button>
          <span>
            {(cursor / 1000).toFixed(2)} / {(total / 1000).toFixed(2)} s
          </span>
          <button
            disabled={frames.length >= 100}
            onClick={() => {
              const next = [...frames];
              next.splice(index + 1, 0, {
                ...frame,
                label: "Pose " + (frames.length + 1),
              });
              set({ ...doc, frames: next });
              focus(index + 1);
            }}
          >
            + Duplicate frame
          </button>
          <button disabled={index === 0} onClick={() => moveFrame(-1)}>
            Earlier
          </button>
          <button
            disabled={index === frames.length - 1}
            onClick={() => moveFrame(1)}
          >
            Later
          </button>
          <button
            disabled={frames.length === 1}
            onClick={() => {
              set({ ...doc, frames: frames.filter((_, i) => i !== index) });
              focus(Math.max(0, index - 1));
            }}
          >
            Delete
          </button>
          {!sim && (
            <button
              className="primary"
              disabled={
                !ready ||
                running ||
                busy ||
                frames.some((f) => !Object.keys(f.pose).length)
              }
              onClick={() => send(frames)}
            >
              Run on LSC
            </button>
          )}
        </header>
        <div className="scroll">
          <div style={{ minWidth: frames.length * 65 + 110 }}>
            <div className="track">
              <span>Scrub</span>
              <input
                aria-label="Timeline"
                type="range"
                min={0}
                max={total}
                value={cursor}
                onChange={(e) => {
                  scrub(+e.target.value);
                }}
              />
            </div>
            {grouped.map((g, n) => (
              <div key={g} className="track">
                <span>{g}</span>
                <div className="lane">
                  {frames.map((f, i) => (
                    <button
                      key={i}
                      title={f.label + " · " + f.ms + " ms"}
                      onClick={() => {
                        focus(i);
                        choose(joints.find((k) => k.split("_")[1] === g)!);
                      }}
                      style={{
                        width: (100 * f.ms) / total + "%",
                        background: Object.keys(f.pose).some(
                          (k) => k.split("_")[1] === g,
                        )
                          ? ["#887020", "#007c73", "#8d4562", "#525158"][n % 4]
                          : "#373638",
                        outline: i === index ? "1px solid white" : "",
                      }}
                    >
                      ◆
                    </button>
                  ))}
                  <i style={{ left: (100 * cursor) / total + "%" }} />
                </div>
              </div>
            ))}
          </div>
        </div>
        <small>
          Editing frame {index + 1} · {frame.label} ·{" "}
          {Object.keys(frame.pose).length} targets. Click a diamond to edit. LSC
          uses timed moves.
        </small>
      </section>
    </div>
  );
}
