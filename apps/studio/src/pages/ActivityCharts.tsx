import { useEffect, useState } from "react";
import { useStudioStore } from "@/stores/studioStore";

export function Throughput() {
  const [samples, save] = useState<number[]>([]);
  const [range, setRange] = useState(20);
  const [paused, pause] = useState(false);
  const [hover, setHover] = useState<number | null>(null);
  const backend = useStudioStore((s) => s.backend);
  useEffect(() => save([]), [backend]);
  useEffect(() => {
    setHover(null);
    if (paused) return;
    let count = 0;
    const off = useStudioStore.subscribe((s, prev) => {
      if (s.telemetrySequence !== prev.telemetrySequence) count++;
    });
    const timer = setInterval(() => {
      const value = count;
      count = 0;
      save((old) => [...old.slice(-39), value]);
    }, 1000);
    return () => {
      off();
      clearInterval(timer);
    };
  }, [backend, paused]);
  const values = samples.slice(-range);
  const peak = Math.max(0, ...values);
  const latest = values[values.length - 1];
  return (
    <section className="box flow">
      <div className="strip">
        <h2>Frames received per second</h2>
        {[20, 40].map((n) => (
          <button
            key={n}
            aria-pressed={range === n}
            onClick={() => {
              setRange(n);
              setHover(null);
            }}
          >
            {n} s
          </button>
        ))}
        <button onClick={() => pause(!paused)}>
          {paused ? "Resume" : "Pause chart"}
        </button>
      </div>
      <div className="totals">
        <span>
          Latest <b>{latest ?? "—"}</b>
        </span>
        <span>
          Peak <b>{peak}</b>
        </span>
        <span>
          Frames <b>{values.reduce((a, b) => a + b, 0)}</b>
        </span>
      </div>
      <div className="samples">
        {Array.from({ length: range }, (_, i) => {
          const value = values[values.length - range + i];
          return (
            <button
              key={i}
              disabled={value === undefined}
              aria-label={range - i - 1 + " seconds ago, " + value + " frames"}
              onMouseEnter={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
              onFocus={() => setHover(i)}
              onBlur={() => setHover(null)}
            >
              <i
                style={{
                  height: (100 * (value ?? 0)) / Math.max(peak, 20) + "%",
                }}
              />
            </button>
          );
        })}
      </div>
      <div className="strip">
        <span>−{range}s</span>
        <span>
          {paused
            ? "Chart paused"
            : hover !== null
              ? range -
                hover -
                1 +
                "s ago · " +
                (values[values.length - range + hover] ?? "—") +
                " frames"
              : latest === undefined
                ? "Collecting samples…"
                : "Received by this browser"}
        </span>
        <span>Now</span>
      </div>
    </section>
  );
}

export function Insights() {
  const events = useStudioStore((s) => s.events);
  const [filter, choose] = useState("");
  const [query, search] = useState("");
  const sources = [...new Set(events.map((e) => e.category))];
  const levels = [...new Set(events.map((e) => e.severity))];
  const selected = events.filter(
    (e) =>
      (!filter || [e.category, e.severity].includes(filter)) &&
      e.message.toLowerCase().includes(query.toLowerCase()),
  );
  function column(items: string[], field: "severity" | "category") {
    return (
      <div>
        <h3>{field === "category" ? "Source" : "Severity"}</h3>
        {items.map((item) => {
          const count = events.filter((e) => e[field] === item).length;
          return (
            <button
              key={item}
              aria-pressed={filter === item}
              onClick={() => choose(filter === item ? "" : item)}
            >
              <i style={{ width: (100 * count) / events.length + "%" }} />
              {item}{" "}
              <strong>
                {count} · {Math.round((100 * count) / events.length)}%
              </strong>
            </button>
          );
        })}
      </div>
    );
  }
  return (
    <section className="box flow">
      <div className="strip">
        <h2>Event distribution</h2>
        {events.length} recent events
      </div>
      <div className="distribution">
        {column(sources, "category")}
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          {sources.flatMap((a, i) =>
            levels.map((z, j) => {
              const count = events.filter(
                (e) => e.category === a && e.severity === z,
              ).length;
              if (!count) return null;
              const y = ((i + 0.5) * 100) / sources.length,
                h = ((j + 0.5) * 100) / levels.length;
              return (
                <path
                  key={a + z}
                  d={"M0 " + y + " C45 " + y + " 55 " + h + " 100 " + h}
                  fill="none"
                  stroke={
                    z === "warning"
                      ? "#ffcc31"
                      : z === "info"
                        ? "#00c7bb"
                        : "#fb7185"
                  }
                  opacity={!filter || [a, z].includes(filter) ? 0.6 : 0.12}
                  strokeWidth={Math.min(22, (50 * count) / events.length)}
                />
              );
            }),
          )}
        </svg>
        {column(levels, "severity")}
      </div>
      <div className="strip">
        <input
          placeholder="Search events"
          aria-label="Search events"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        <button
          onClick={() => {
            choose("");
            search("");
          }}
        >
          Clear filters
        </button>
      </div>
      <div className="feed">
        {selected.length ? (
          [...selected].reverse().map((e) => (
            <article key={e.sequence + e.timestamp_utc}>
              <strong>
                {e.category} · {e.severity}
              </strong>
              <p>{e.message}</p>
              <time>{new Date(e.timestamp_utc).toLocaleTimeString()}</time>
            </article>
          ))
        ) : (
          <p>No matching events</p>
        )}
      </div>
    </section>
  );
}
