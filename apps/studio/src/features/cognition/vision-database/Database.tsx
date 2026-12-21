import { useState, useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, useData } from "../api";
type Person = {
  id: string;
  full_name: string;
  role: string;
  department: string;
  organization: string;
  email: string;
  description: string;
  consent: boolean;
  active: boolean;
  embeddings: number;
  samples: number;
  enrollment: string;
  updated_at: string;
};
type Sample = {
  id: string;
  quality: number;
  created_at: string;
  model: string;
  version: string;
  sample_id: string;
};
const fields = [
  "full_name",
  "role",
  "department",
  "organization",
  "email",
  "description",
] as const;
function Photo({ id }: { id: string }) {
  const { data } = useData<Blob>("odin/samples/" + id);
  const [url, set] = useState("");
  useEffect(() => {
    if (data) {
      const src = URL.createObjectURL(data);
      set(src);
      return () => URL.revokeObjectURL(src);
    }
  }, [data]);
  return url ? <img width="128" src={url} alt="Reference sample" /> : null;
}
function Capture({ upload }: { upload: (b: Blob) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [live, set] = useState(false),
    [err, error] = useState("");
  useEffect(() => {
    if (!live) return;
    let active = true,
      stream: MediaStream | undefined;
    async function start() {
      stream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: false,
      });
      if (!active) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      video.current!.srcObject = stream;
      await video.current!.play();
    }
    start().catch((e) => {
      error(String(e));
      set(false);
    });
    return () => {
      active = false;
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, [live]);
  return (
    <div>
      <button onClick={() => set(!live)}>
        {live ? "Stop camera" : "Open camera"}
      </button>
      {err}
      {live && (
        <>
          <video muted playsInline ref={video} />
          <button
            onClick={() => {
              const v = video.current!;
              if (!v.videoWidth) return;
              const c = document.createElement("canvas");
              c.width = v.videoWidth;
              c.height = v.videoHeight;
              c.getContext("2d")!.drawImage(v, 0, 0);
              c.toBlob((b) => {
                if (b) upload(b);
              }, "image/jpeg");
              set(false);
            }}
          >
            Capture & save
          </button>
        </>
      )}
    </div>
  );
}
export function Database() {
  const client = useQueryClient();
  const [tab, go] = useState("People"),
    [q, search] = useState(""),
    [filter, apply] = useState(""),
    [page, move] = useState(1),
    [id, select] = useState(""),
    [editing, edit] = useState(false),
    [msg, show] = useState(""),
    [busy, wait] = useState(false);
  const [matches, setMatches] = useState<
    { full_name: string; similarity: number }[] | null
  >(null);
  const health = useData<{
    provider: string;
    connected: boolean;
    encoder: boolean;
    model?: string;
    warning: string;
  }>("odin/database/health", 15000);
  const ok = health.data?.connected;
  const stats = useData<Record<string, number | string>>(
    ok ? "odin/database/stats" : "",
  );
  const list = useData<{ items: Person[]; total: number }>(
    ok
      ? "odin/persons?page=" +
          page +
          "&q=" +
          encodeURIComponent(q) +
          (filter ? "&active=" + filter : "")
      : "",
  );
  const detail = useData<Person>(ok && id ? "odin/persons/" + id : "");
  const p = detail.data;
  const related = useData<Sample[]>(
    ok && id && ["Enrollment", "Embeddings"].includes(tab)
      ? "odin/persons/" +
          id +
          (tab === "Enrollment" ? "/samples" : "/embeddings")
      : "",
  );
  const log = useData<Record<string, string>[]>(
    ok && ["Audit", "Objects"].includes(tab) ? "odin/" + tab.toLowerCase() : "",
  );
  async function change(path: string, method: string, body?: unknown) {
    if (busy) return;
    if (
      method === "DELETE" &&
      !confirm(
        "Permanently delete this record and dependent samples and embeddings?",
      )
    )
      return;
    wait(true);
    setMatches(null);
    show("");
    try {
      const r = await api<Person>(
        "odin/" + path + (method === "DELETE" ? "?confirm=true" : ""),
        method,
        body,
      );
      if (path === "persons") {
        select(r.id);
        search("");
        apply("");
        move(1);
      }
      if (method === "DELETE" && path.startsWith("persons/")) {
        select("");
        move(1);
        go("People");
      }
      edit(false);
      await client.invalidateQueries({ queryKey: ["cognition"] });
      show(
        path.endsWith("/regenerate")
          ? "Embeddings rebuilt"
          : method === "DELETE"
            ? "Deleted"
            : "Saved",
      );
    } catch (e) {
      show(String(e));
    } finally {
      wait(false);
    }
  }
  const upload = (file: Blob) => {
    if (file.size > 5242880) {
      show("Maximum size 5 MiB");
      return;
    }
    void change("persons/" + id + "/samples", "POST", file);
  };
  if (health.isLoading) return <p>Checking ODIN…</p>;
  if (!ok)
    return (
      <section className="panel">
        <h2>Database unavailable · {health.data?.provider}</h2>
        {health.error?.message} Check credentials and migration.{" "}
        <button onClick={() => health.refetch()}>Retry</button>
      </section>
    );
  const pageError = [list, stats, detail, related, log].find(
    (r) => r.error,
  )?.error;
  return (
    <>
      <header>
        <h1>ODIN Database</h1>
        <b>● {health.data?.provider}</b>
        {health.data?.provider === "memory" && "Temporary · cleared on restart"}
        <button
          className="primary"
          onClick={() => {
            select("");
            edit(true);
            go("People");
          }}
        >
          Add person
        </button>
      </header>
      <div className="cgCards">
        {["people", "active", "samples", "embeddings"].map((k) => (
          <div className="panel" key={k}>
            {k}
            <h1>{stats.data?.[k] ?? "—"}</h1>
          </div>
        ))}
      </div>
      <small>
        Last change · {stats.data?.modified || "None"} ·{" "}
        {health.data?.encoder
          ? health.data.model + " enabled"
          : health.data?.warning || "No embedding model"}
      </small>
      {ok && health.data?.encoder && (
        <details className="panel">
          <summary>Search by face</summary>
          <label>
            Use an authorized photo. The query image is discarded. Scores show
            similarity only.
            <input
              type="file"
              disabled={busy}
              accept="image/png,image/jpeg"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file) return;
                wait(true);
                show("");
                setMatches(null);
                try {
                  setMatches(await api("odin/search", "POST", file));
                } catch (err) {
                  show(String(err));
                } finally {
                  wait(false);
                }
              }}
            />
          </label>
          {matches?.length === 0 && (
            <p>No active profiles with compatible embeddings</p>
          )}
          {matches?.map((m, i) => (
            <p key={i}>
              {m.full_name} · {m.similarity.toFixed(3)}
            </p>
          ))}
        </details>
      )}
      <div className="cgRow">
        {["People", "Enrollment", "Embeddings", "Objects", "Audit"].map((k) => (
          <button
            key={k}
            aria-pressed={tab === k}
            onClick={() => {
              go(k);
              edit(false);
              show("");
            }}
          >
            {k}
          </button>
        ))}
      </div>
      <output role="status">
        {pageError?.message ||
          msg ||
          ([stats, list, detail, related, log].some((x) => x.isLoading) || busy
            ? "Working…"
            : "")}
      </output>
      {tab === "Audit" || tab === "Objects" ? (
        <div className="panel">
          {log.data?.map((row) => (
            <p key={row.id}>
              {row.created_at} · {row.action || row.label} {row.actor}{" "}
              {row.subject}
            </p>
          ))}
          {!log.data?.length && "No records"}
        </div>
      ) : (
        <div className="cgSplit">
          <section className="panel min-w-0">
            {tab === "People" ? (
              <>
                <div className="cgRow">
                  <input
                    type="search"
                    placeholder="Search people"
                    value={q}
                    onChange={(e) => {
                      search(e.target.value);
                      move(1);
                    }}
                  />
                  <select
                    aria-label="Recognition filter"
                    value={filter}
                    onChange={(e) => {
                      apply(e.target.value);
                      move(1);
                    }}
                  >
                    <option value="">All profiles</option>
                    <option value="true">Active</option>
                    <option value="false">Inactive</option>
                  </select>
                </div>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Person</th>
                        <th>Recognition</th>
                        <th>Enrollment</th>
                        <th>Vectors</th>
                      </tr>
                    </thead>
                    <tbody>
                      {list.data?.items.map((r) => (
                        <tr key={r.id}>
                          <td>
                            <button
                              aria-pressed={id === r.id}
                              onClick={() => {
                                select(r.id);
                                edit(false);
                                show("");
                              }}
                            >
                              {r.full_name}
                            </button>
                          </td>
                          <td>{r.active ? "Active" : "Inactive"}</td>
                          <td>{r.enrollment}</td>
                          <td>{r.embeddings}/20</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {!list.data?.items.length && <p>No matching people</p>}
                <div className="cgRow">
                  <button disabled={page === 1} onClick={() => move(page - 1)}>
                    Previous
                  </button>
                  {page} · {list.data?.total} records
                  <button
                    disabled={page * 10 >= (list.data?.total ?? 0)}
                    onClick={() => move(page + 1)}
                  >
                    Next
                  </button>
                </div>
              </>
            ) : !p ? (
              <p>Select a profile in People.</p>
            ) : (
              <>
                <h2>{p.full_name}</h2>
                {tab === "Enrollment" &&
                  (p.consent ? (
                    <>
                      <label>
                        JPEG or PNG · 5 MiB maximum
                        <input
                          type="file"
                          accept="image/png,image/jpeg"
                          disabled={busy}
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            if (f) upload(f);
                            e.target.value = "";
                          }}
                        />
                      </label>
                      <Capture key={id} upload={upload} />
                    </>
                  ) : (
                    <p>Edit this profile and record consent first.</p>
                  ))}
                {!related.data?.length && (
                  <p>
                    No{" "}
                    {tab === "Enrollment" ? "reference samples" : "embeddings"}
                  </p>
                )}
                {related.data?.map((r) => (
                  <div key={r.id} className="cgRow">
                    {r.model ? (
                      <span>
                        {r.model} · {r.version} ·{" "}
                        {r.sample_id
                          ? "sample " + r.sample_id
                          : "Legacy vector · no photo"}
                      </span>
                    ) : (
                      <>
                        <Photo id={r.id} />
                        <label>
                          Replace image
                          <input
                            type="file"
                            accept="image/jpeg,image/png"
                            disabled={busy}
                            onChange={(e) => {
                              const f = e.target.files?.[0];
                              e.target.value = "";
                              if (
                                f &&
                                confirm(
                                  "Replace this photo and its embeddings?",
                                )
                              )
                                void change("samples/" + r.id, "PUT", f);
                            }}
                          />
                        </label>
                      </>
                    )}
                    Contrast {r.quality} · {r.created_at}
                    {!r.model && health.data?.encoder && (
                      <button
                        onClick={() =>
                          change("samples/" + r.id + "/regenerate", "POST")
                        }
                      >
                        Regenerate
                      </button>
                    )}
                    <button
                      onClick={() =>
                        change(
                          (r.model ? "embeddings/" : "samples/") + r.id,
                          "DELETE",
                        )
                      }
                    >
                      Delete
                    </button>
                  </div>
                ))}
              </>
            )}
          </section>
          <aside className="panel">
            {editing ? (
              <form
                key={id}
                onSubmit={(e) => {
                  e.preventDefault();
                  const fd = new FormData(e.currentTarget);
                  if (
                    p?.consent &&
                    !fd.has("consent") &&
                    !confirm(
                      "Withdraw consent and permanently delete reference images and embeddings?",
                    )
                  )
                    return;
                  void change(
                    id ? "persons/" + id : "persons",
                    id ? "PATCH" : "POST",
                    {
                      ...Object.fromEntries(fields.map((k) => [k, fd.get(k)])),
                      consent: fd.has("consent"),
                      active: fd.has("consent") && fd.has("active"),
                    },
                  );
                }}
              >
                <h2>{id ? "Edit person" : "New person"}</h2>
                {fields.map((k) => (
                  <label key={k}>
                    {k === "description"
                      ? "About this member"
                      : k.replace("_", " ")}
                    {k === "description" ? (
                      <textarea
                        name={k}
                        rows={5}
                        maxLength={1000}
                        defaultValue={p?.description ?? ""}
                        style={{
                          width: "100%",
                          color: "inherit",
                          background: "transparent",
                          borderRadius: 12,
                          padding: 10,
                        }}
                      />
                    ) : (
                      <input
                        name={k}
                        type={k === "email" ? "email" : "text"}
                        required={k === "full_name"}
                        defaultValue={p?.[k] ?? ""}
                      />
                    )}
                  </label>
                ))}
                <label>
                  <input
                    type="checkbox"
                    name="consent"
                    defaultChecked={!!p?.consent}
                  />{" "}
                  Enrollment consent recorded
                </label>
                <label>
                  <input
                    type="checkbox"
                    name="active"
                    defaultChecked={!!p?.active}
                  />{" "}
                  Enable recognition
                </label>
                <button className="primary" disabled={busy}>
                  Save person
                </button>
                <button type="button" onClick={() => edit(false)}>
                  Cancel
                </button>
              </form>
            ) : p ? (
              <>
                <h2>{p.full_name}</h2>
                <div className="cgRow">
                  <button onClick={() => go("Enrollment")}>
                    Manage photos
                  </button>
                  <button
                    disabled={
                      busy || !p.consent || !p.samples || !health.data?.encoder
                    }
                    onClick={() =>
                      change("persons/" + id + "/regenerate", "POST")
                    }
                  >
                    Rebuild all photo embeddings
                  </button>
                </div>
                {fields.slice(1).map((k) => (
                  <p key={k}>
                    {k === "description" ? "About" : k} · {p[k] || "—"}
                  </p>
                ))}
                <p>
                  {p.consent ? "Consent recorded" : "No consent"} ·{" "}
                  {p.enrollment}
                </p>
                <progress max={20} value={p.embeddings} />
                <p>
                  {p.samples} samples · {p.embeddings}/20 embeddings
                </p>
                <small>{p.updated_at}</small>
                <div className="cgRow">
                  <button
                    onClick={() => {
                      go("People");
                      edit(true);
                    }}
                  >
                    Edit
                  </button>
                  <button
                    disabled={busy||!p.consent}
                    onClick={() =>
                      change("persons/" + id, "PATCH", { active: !p.active })
                    }
                  >
                    {p.active ? "Deactivate" : "Activate"}
                  </button>
                  <button disabled={busy} onClick={() => change("persons/" + id, "DELETE")}>
                    Delete person
                  </button>
                </div>
              </>
            ) : (
              <p>Select a person to inspect their profile.</p>
            )}
          </aside>
        </div>
      )}
    </>
  );
}
