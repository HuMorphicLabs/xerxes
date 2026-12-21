import { useState } from "react";
import { Link, NavLink, useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { api, useData } from "./api";
import { Database } from "./vision-database/Database";
import "./style.css";
type Service = {
  id: string;
  name: string;
  description: string;
  provider: string;
  status: string;
  capabilities: string[];
  active: boolean;
  error: string;
  configuration: unknown;
  calls: number;
  playback?: string;
  queued?: number;
};
type Overview = {
  services: Service[];
  events: {
    event_id: string;
    event_type: string;
    source: string;
    timestamp: string;
  }[];
};
const paths = [
  "overview",
  "eblis",
  "odin",
  "vision-database",
  "echo",
  "vesper",
  "kratos",
];
export function Cognition() {
  const { section = "overview" } = useParams();
  const [signed, sign] = useState(!!sessionStorage.getItem("xerxes.cognition"));
  const client = useQueryClient();
  return (
    <div className="workbench cg">
      <header>
        <strong>COGNITIVE SYSTEMS</strong>
        {signed ? (
          <button
            onClick={() => {
              sessionStorage.removeItem("xerxes.cognition");
              client.removeQueries({ queryKey: ["cognition"] });
              sign(false);
            }}
          >
            Sign out
          </button>
        ) : null}
      </header>
      <div className="cgRow">
        {paths.map((p) => (
          <NavLink key={p} to={"/cognition/" + p}>
            {p === "overview"
              ? "Overview"
              : p === "vision-database"
                ? "ODIN Database"
                : p.toUpperCase()}
          </NavLink>
        ))}
        <Link to="/intelligence">Camera lab</Link>
      </div>
      {!signed ? (
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault();
            sessionStorage.setItem(
              "xerxes.cognition",
              String(new FormData(e.currentTarget).get("token")).trim(),
            );
            sign(true);
          }}
        >
          <h2>Connect to cognitive services</h2>
          <label>
            Admin or viewer token
            <input type="password" required name="token" />
          </label>
          <button className="primary">Connect</button>
        </form>
      ) : section === "vision-database" ? (
        <Database />
      ) : (
        <Systems key={section} section={section} />
      )}
    </div>
  );
}
function Systems({ section }: { section: string }) {
  const client = useQueryClient();
  const state = useData<Overview>("cognition/status", 2000);
  const history = useData<unknown[]>(
    section === "eblis" ? "eblis/tasks" : "",
    3000,
  );
  const [input, type] = useState(
    (
      {
        eblis: "Check all cognitive systems",
        kratos: "Standing",
        echo: "Hello Xerxes",
        vesper: "Hello",
      } as Record<string, string>
    )[section] ?? "",
  );
  const [result, set] = useState<unknown>(),
    [busy, wait] = useState(false);
  async function invoke(path: string, text?: string) {
    wait(true);
    try {
      set(
        await api(
          path,
          path === "kratos/skills" ? "GET" : "POST",
          text ? { text } : undefined,
        ),
      );
      await client.invalidateQueries({ queryKey: ["cognition"] });
    } catch (e) {
      set(String(e));
    } finally {
      wait(false);
    }
  }
  if (state.error)
    return (
      <p role="alert">{state.error.message} · Sign out to replace the token.</p>
    );
  if (!state.data) return <p>Loading services…</p>;
  const all = section === "overview";
  return (
    <>
      <h1>{all ? "Cognitive overview" : section.toUpperCase()}</h1>
      <div className="cgCards">
        {state.data.services
          .filter((s) => all || section === s.id)
          .map((s) => (
            <section className="panel" key={s.id}>
              <Link to={"/cognition/" + s.id}>
                <b>{s.name}</b>
              </Link>
              <p>{s.description}</p>
              <strong>{s.status}</strong> · {s.provider}
              <p>{s.capabilities.join(" · ")}</p>
              <small>
                {s.active ? "Busy" : "Idle"} · {s.calls} calls {s.playback}{" "}
                {s.queued !== undefined && s.queued + " queued"}
              </small>
              {s.error && <p role="alert">{s.error}</p>}
              {!all && (
                <>
                  <pre>{JSON.stringify(s.configuration, null, 2)}</pre>
                  <div className="cgRow">
                    {[
                      "start",
                      "stop",
                      "restart",
                      s.status === "DISABLED" ? "enable" : "disable",
                      "test",
                      ...s.capabilities.filter((k) =>
                        ["cancel", "discover"].includes(k),
                      ),
                    ].map((a) => (
                      <button
                        disabled={busy}
                        key={a}
                        onClick={() =>
                          invoke("cognition/services/" + section + "/" + a)
                        }
                      >
                        {a}
                      </button>
                    ))}
                  </div>
                </>
              )}
            </section>
          ))}
      </div>
      {section === "odin" && (
        <div className="cgRow">
          <Link to="/cognition/vision-database">Open ODIN Database</Link>
          <Link to="/intelligence">Camera preview</Link>
        </div>
      )}
      {section === "kratos" && (
        <button onClick={() => invoke("kratos/skills")}>List skills</button>
      )}
      {!all && section !== "odin" && (
        <form
          className="cgRow"
          onSubmit={(e) => {
            e.preventDefault();
            void invoke(
              section +
                "/" +
                (section === "kratos"
                  ? "preview"
                  : section === "eblis"
                    ? "command"
                    : "test"),
              input,
            );
          }}
        >
          <input
            aria-label="Command"
            required
            value={input}
            onChange={(e) => type(e.target.value)}
          />
          <button className="primary" disabled={busy}>
            {section === "kratos"
              ? "Dry run"
              : section === "echo"
                ? "Simulate transcript"
                : "Submit"}
          </button>
        </form>
      )}
      {result !== undefined && (
        <pre role="status">{JSON.stringify(result, null, 2)}</pre>
      )}
      {section === "eblis" && (
        <details>
          <summary>Task history</summary>
          <pre>{JSON.stringify(history.data, null, 2)}</pre>
        </details>
      )}
      <section className="panel">
        <h2>Recent events</h2>
        {state.data.events
          .filter((e) => all || section === e.source)
          .slice(0, 10)
          .map((e) => (
            <p key={e.event_id}>
              {new Date(e.timestamp).toLocaleTimeString()} ·{" "}
              {e.source.toUpperCase()} · {e.event_type}
            </p>
          ))}
      </section>
    </>
  );
}
