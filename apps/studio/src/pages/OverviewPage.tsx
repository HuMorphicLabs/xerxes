import { Throughput, Insights } from "./ActivityCharts";
import { useState, useEffect, useRef } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  Timer,
  Boxes,
  Radio,
  LayoutGrid,
  List,
  Maximize2,
  Minimize2,
  Send,
  ChevronDown,
  CheckCircle2,
  CircleDashed,
} from "lucide-react";
import { ConnectionPanel } from "@/components/controls/ConnectionPanel";
import { JointInspector } from "@/components/robot/JointInspector";
import { BottomDock } from "@/components/controls/BottomDock";
import { useStudioStore } from "@/stores/studioStore";
import { Performance } from "./Performance";

export function Assistant() {
  const thread = useRef<HTMLDivElement>(null);
  const [question, ask] = useState("");
  const [history, save] = useState<string[]>([]);
  useEffect(() => {
    if (thread.current) thread.current.scrollTop = thread.current.scrollHeight;
  }, [history]);
  const s = useStudioStore();
  const ready = s.joints.filter((j) => j.calibrated).length;
  function answer(q: string) {
    const joint = s.joints.find((j) =>
      q.toLowerCase().replaceAll(" ", "_").includes(j.name),
    );
    const reply = joint
      ? joint.name +
        " · " +
        (joint.calibrated ? "Calibrated" : "Pending calibration") +
        " · Channel " +
        (joint.servo_channel ?? "unassigned")
      : /calibr|servo/i.test(q)
        ? ready +
          " of " +
          s.joints.length +
          " reported joints calibrated. Open Calibration to review each channel."
        : /motion|walk/i.test(q)
          ? "Open Motion Studio to choose a motion and review its keyframes."
          : /connect|port/i.test(q)
            ? "Open Connection above the profile icon to scan USB HID and serial devices and select your LSC-24CH."
            : /status|robot|state/i.test(q)
              ? s.backend + " · " + s.connectionStatus + " · " + s.robotState
              : "Ask about status, calibration, connection, motion or a joint by name.";
    save((h) => [...h.slice(-8), q, reply]);
    ask("");
  }
  return (
    <div className="answers">
      <div className="thread" ref={thread}>
        <p>Local assistant · Read only</p>
        <p className="bubble">How is Xerxes doing?</p>
        <h2>Robot summary</h2>
        <p>
          Runtime {s.connectionStatus} · {s.simulated ? "Simulated" : s.robotState==="OFFLINE" ? "LSC offline" : "LSC · "+s.robotState} ·{" "}
          {s.robotState}
        </p>
        <div className="summary">
          <b>{s.joints.length} joints reported</b>
          <progress max={s.joints.length || 1} value={ready} />
          <p>
            {ready} calibrated · {s.joints.length - ready} pending
          </p>
          <p>
            Sensor feedback on{" "}
            {s.joints.filter((j) => j.feedback_available).length} joints
          </p>
        </div>
        <div aria-live="polite">
          {history.map((line, i) => (
            <p key={i} className={i % 2 ? "" : "bubble"}>
              {line}
            </p>
          ))}
        </div>
      </div>
      {["How do I connect?", "Review calibration", "Check robot status"].map(
        (q) => (
          <button key={q} onClick={() => answer(q)}>
            → {q}
          </button>
        ),
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (question.trim()) answer(question);
        }}
      >
        <input
          aria-label="Ask about Xerxes"
          placeholder="Ask about Xerxes"
          value={question}
          onChange={(e) => ask(e.target.value)}
        />
        <button disabled={!question.trim()} aria-label="Send question">
          <Send size={16} />
        </button>
      </form>
    </div>
  );
}

export function OverviewPage() {
  const s = useStudioStore();
  const [params, set] = useSearchParams();
  const page = params.get("view") || "Operations";
  const panel = params.get("panel") ?? "Chat";
  const [detail, showDetail] = useState("");
  const implicit = !params.has("panel");
  useEffect(() => {
    function escape(event: KeyboardEvent) {
      if (event.key === "Escape" && params.has("panel") && panel) {
        const next = new URLSearchParams(params);
        next.set("panel", "");
        set(next);
      }
    }
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [params, panel, set]);
  const [filter, choose] = useState("View all");
  const [grid, toggle] = useState(false);
  const wide = params.get("layout") === "wide";
  function expand(value: boolean) {
    update("layout", value ? "wide" : "normal");
  }
  const [mode, chart] = useState("Calibration");
  const [query, search] = useState("");
  const [group, pick] = useState("");
  function update(key: string, value: string) {
    const next = new URLSearchParams(params);
    next.set(key, value);
    if (key !== "layout") next.delete("layout");
    set(next);
  }
  const joints = s.joints;
  const groups = [...new Set(joints.map((j) => j.group))];
  const visible = joints.filter(
    (j) =>
      (!group || group === j.group) &&
      j.name
        .toLowerCase()
        .includes(query.toLowerCase().trim().replaceAll(" ", "_")) &&
      (filter === "View all" ||
        (filter === "Verified"
          ? j.calibrated
          : filter === "Feedback"
            ? j.feedback_available
            : !j.calibrated)),
  );
  const ready = joints.filter((j) => j.calibrated).length;
  const cards = [
    [Activity, "Reported joints", joints.length, "/22", "tracker"],
    [Timer, "Link latency", s.latencyMs ?? "—", "ms", "connection"],
    [Boxes, "Calibrated", ready, "/" + joints.length, "tracker"],
    [
      Radio,
      "Sensor feedback",
      joints.filter((j) => j.feedback_available).length,
      " joints",
      "tracker",
    ],
  ] as const;
  function jump(id: string) {
    document.getElementById(id)?.scrollIntoView?.({ block: "center" });
  }
  return (
    <>
      <div className="folders">
        {["Operations", "Throughput", "Insights"].map((t) => (
          <button
            key={t}
            aria-pressed={t === page}
            onClick={() => update("view", t)}
          >
            {t}
          </button>
        ))}
      </div>
      <div
        className={
          "overview " +
          (!panel ? "solo " : implicit ? "auto-side " : "") +
          (wide && page === "Operations" ? "expanded" : "")
        }
      >
        <div className="sheet" key={page} data-view={page}>
          {page === "Throughput" ? (
            <>
              <Throughput />
              <Performance />
            </>
          ) : page === "Insights" ? (
            <>
              <Insights />
              <JointInspector />
            </>
          ) : (
            <>
              <div className="metrics">
                <div className="kpis">
                  {cards.map(([Icon, title, value, unit, id], i) => (
                    <button
                      key={title}
                      className="metric"
                      onClick={() => {
                        pick("");
                        search("");
                        choose(
                          i === 2
                            ? "Verified"
                            : i === 3
                              ? "Feedback"
                              : "View all",
                        );
                        jump(id);
                      }}
                    >
                      <span>
                        <Icon size={15} />
                        <ArrowUpRight size={14} />
                      </span>
                      {title}
                      <strong>
                        {value}
                        <small>{unit}</small>
                        <i aria-hidden="true" />
                      </strong>
                    </button>
                  ))}
                </div>
                <section className="box performance">
                  <div className="strip">
                    <h2>Joint coverage</h2>
                    {["Calibration", "Feedback"].map((t) => (
                      <button
                        key={t}
                        aria-pressed={mode === t}
                        onClick={() => chart(t)}
                      >
                        {t}
                      </button>
                    ))}
                  </div>
                  <div className="dots" key={mode}>
                    {groups.length ? (
                      groups.map((g) => {
                        const rows = joints.filter((j) => j.group === g);
                        const count = rows.filter((j) =>
                          mode === "Calibration"
                            ? j.calibrated
                            : j.feedback_available,
                        ).length;
                        return (
                          <button
                            key={g}
                            title={g + " · " + count + " / " + rows.length}
                            aria-pressed={group === g}
                            onClick={() => {
                              pick(group === g ? "" : g);
                              choose("View all");
                              search("");
                              jump("tracker");
                            }}
                          >
                            <span>
                              {count}/{rows.length}
                            </span>
                            <i
                              style={{
                                backgroundImage:
                                  "linear-gradient(to top,#00c7b7 " +
                                  (100 * count) / rows.length +
                                  ("%, " +
                                    (count === 0 && g !== group
                                      ? "var(--line)"
                                      : "#ffc330") +
                                    " 0)"),
                              }}
                            />
                            {g.replaceAll("_", " ")}
                          </button>
                        );
                      })
                    ) : (
                      <p>Waiting for joint telemetry</p>
                    )}
                  </div>
                  <div className="strip">
                    <span>
                      ● {mode === "Calibration" ? "Verified" : "Available"}{" "}
                      <b style={{ color: "var(--sub)" }}>○ Pending</b>
                    </span>
                    <Link to="/calibration">Review joints</Link>
                  </div>
                </section>
              </div>
              <section className="box" id="tracker">
                <div className="strip">
                  <h2>Joint tracker</h2>
                  {["View all", "Verified", "Pending", "Feedback"].map((t) => (
                    <button
                      key={t}
                      aria-pressed={filter === t}
                      onClick={() => {
                        choose(t);
                        pick("");
                        search("");
                      }}
                    >
                      {t}
                    </button>
                  ))}
                  <button
                    aria-label="Toggle grid"
                    onClick={() => toggle(!grid)}
                  >
                    {grid ? <List /> : <LayoutGrid />}
                  </button>
                  <button
                    aria-label="Expand tracker"
                    aria-pressed={wide}
                    onClick={() => expand(!wide)}
                  >
                    {wide ? <Minimize2 /> : <Maximize2 />}
                  </button>
                </div>
                <div className="tools">
                  <input
                    aria-label="Search joints"
                    placeholder="Search joints…"
                    value={query}
                    onChange={(e) => search(e.target.value)}
                  />
                  <select
                    aria-label="Joint group"
                    value={group}
                    onChange={(e) => pick(e.target.value)}
                  >
                    <option value="">All groups</option>
                    {groups.map((g) => (
                      <option key={g}>{g}</option>
                    ))}
                  </select>
                </div>
                <div
                  key={filter + String(grid) + group}
                  className={grid ? "rows tiles" : "rows"}
                >
                  {visible.map((j) => (
                    <div className="joint-line" key={j.name}>
                      <button
                        aria-pressed={
                          panel === "Inspector" &&
                          s.selectedJointName === j.name
                        }
                        onClick={() => {
                          s.selectJoint(j.name);

                          update("panel", "Inspector");
                          requestAnimationFrame(() => jump("side"));
                        }}
                      >
                        {j.calibrated ? (
                          <CheckCircle2 color="#00ab9b" />
                        ) : (
                          <CircleDashed />
                        )}
                        <b>
                          {j.name.replaceAll("_", " ")}
                          <small>{j.group.replaceAll("_", " ")}</small>
                        </b>
                        <span>
                          {j.servo_channel === null
                            ? "Unassigned"
                            : "CH " + j.servo_channel}
                        </span>
                        <span className="jointStatus">
                          {j.calibrated ? "Verified" : "Pending"}
                        </span>
                        <span>Est. {j.estimated_deg?.toFixed(1) ?? "—"}°</span>
                        <ArrowUpRight />
                      </button>
                      <button
                        className="disclose"
                        aria-expanded={detail === j.name}
                        aria-label={"Details for " + j.name}
                        onClick={() =>
                          showDetail(detail === j.name ? "" : j.name)
                        }
                      >
                        <ChevronDown />
                      </button>
                      {detail === j.name && (
                        <div className="readings">
                          <span>
                            Commanded {j.commanded_deg?.toFixed(2) ?? "—"}°
                          </span>
                          <span>
                            Measured{" "}
                            {j.feedback_available && j.measured_deg !== null
                              ? j.measured_deg.toFixed(2) + "°"
                              : "N/A"}
                          </span>
                          <span>
                            Limits {j.limits_deg?.join(" to ") ?? "N/A"}
                          </span>
                          <Link to="/calibration">Calibration ↗</Link>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
                {!visible.length && (
                  <p className="p-5">
                    {joints.length
                      ? "No matching joints"
                      : "Waiting for the Xerxes runtime"}
                  </p>
                )}
              </section>
            </>
          )}
          <div id="connection">
            <ConnectionPanel />
          </div>
        </div>
        {!panel && (
          <div className="strip quick">
            <span>
              External feedback ·{" "}
              <span>
                {joints.some((j) => j.feedback_available)
                  ? "Available"
                  : "Unavailable"}
              </span>
            </span>
            {["Chat", "Feed", "Inspector", "Logs"].map((t) => (
              <button
                key={t}
                onClick={() => {
                  update("panel", t);
                  requestAnimationFrame(() => jump("side"));
                }}
              >
                {t}
              </button>
            ))}
          </div>
        )}
        {panel && (
          <section id="side" className="box">
            <div className="strip">
              <h2>Xerxes</h2>
              <button
                aria-label="Close panel"
                onClick={() => update("panel", "")}
              >
                ×
              </button>
              {["Chat", "Feed", "Inspector", "Logs"].map((t) => (
                <button
                  key={t}
                  aria-pressed={panel === t}
                  onClick={() => update("panel", t)}
                >
                  {t}
                </button>
              ))}
            </div>
            <div hidden={panel !== "Chat"}>
              <Assistant />
            </div>
            {panel === "Feed" ? (
              <div className="feed">
                {s.events.length ? (
                  [...s.events].reverse().map((e) => (
                    <article key={e.timestamp_utc + e.sequence}>
                      <strong>
                        {e.category} · {e.severity}
                      </strong>
                      <p>{e.message}</p>
                      <time>
                        {new Date(e.timestamp_utc).toLocaleTimeString()}
                      </time>
                    </article>
                  ))
                ) : (
                  <p>No runtime events received.</p>
                )}
              </div>
            ) : panel === "Logs" ? (
              <BottomDock />
            ) : panel === "Inspector" ? (
              <JointInspector />
            ) : null}
            {panel !== "Inspector" && (
              <p className="p-4">
                External feedback ·{" "}
                <span>
                  {joints.some((j) => j.feedback_available)
                    ? "Available"
                    : "Unavailable"}
                </span>
              </p>
            )}
          </section>
        )}
      </div>
    </>
  );
}
