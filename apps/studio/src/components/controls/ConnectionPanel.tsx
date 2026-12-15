import { useEffect, useState } from "react";
import { useStudioStore } from "@/stores/studioStore";

type Link = {
  backend: string;
  physical: boolean;
  connected: boolean;
  port: string | null;
  state: string;
  busy: boolean;
  error: string | null;
};
type Device = { port: string; description: string; kind: string };
async function read(path: string, options?: RequestInit) {
  const res = await fetch("/api/v1/" + path, options);
  const value = await res.json();
  if (!res.ok) throw Error(value.detail ?? "Runtime unavailable");
  return value;
}

export function ConnectionPanel() {
  const [link, setLink] = useState<Link>();
  const [ports, setPorts] = useState<Device[]>([]);
  const [selection, select] = useState("");
  const [pending, setPending] = useState(false);
  const [message, show] = useState("");
  const [refresh, scan] = useState(0);
  const armed = useStudioStore((s) => s.armed);
  useEffect(() => {
    if (pending) return;
    let disposed = false;
    let timer: number;
    async function poll() {
      try {
        const [state, inventory] = await Promise.all([
          read("connection"),
          read("devices"),
        ]);
        if (disposed) return;
        setLink(state);
        setPorts(
          inventory.devices.filter(
            (d: Device) => d.kind === "serial_port" && d.port,
          ),
        );
      } catch {
        if (!disposed) {
          setPorts([]);
          setLink(undefined);
        }
      } finally {
        if (!disposed) timer = window.setTimeout(poll, 2500);
      }
    }
    void poll();
    return () => {
      disposed = true;
      window.clearTimeout(timer);
    };
  }, [pending, refresh]);
  async function change(port: string | null) {
    if (
      port &&
      !window.confirm(
        "Open " +
          port +
          " for this LSC-24CH session? Motion will start disarmed.",
      )
    )
      return;
    setPending(true);
    show("");
    const token = sessionStorage.getItem("xerxes.token");
    try {
      const next: Link = await read("connection", {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: "Bearer " + token } : {}),
        },
        body: JSON.stringify({ port }),
      });
      setLink(next);
      select("");
      window.dispatchEvent(new Event("xerxes-connection"));
    } catch (e) {
      show(String(e));
    } finally {
      setPending(false);
    }
  }
  const blocked = armed || pending || !link || link.busy;
  const hasPort = ports.some((p) => p.port === selection);
  return (
    <div className="workbench">
      <section className="panel">
        <header>
          <h1>Robot connection</h1>
          <span
            className={link?.connected ? "text-emerald-400" : "text-blue-300"}
          >
            {!link
              ? "Checking runtime"
              : link.connected
                ? "LSC-24CH / " + link.port + " / 9600 baud"
                : "Serial disconnected"}
          </span>
          {(link?.connected || link?.state === "FAULT") && (
            <button disabled={blocked} onClick={() => change(null)}>
              Disconnect
            </button>
          )}
        </header>
        {!link?.connected && (
          <div className="flex flex-wrap gap-2 items-center mt-3">
            <select
              aria-label="LSC serial port"
              value={hasPort ? selection : ""}
              onChange={(e) => select(e.target.value)}
            >
              <option value="">
                {ports.length
                  ? "Choose the LSC port"
                  : "No serial ports detected"}
              </option>
              {ports.map((d) => (
                <option key={d.port} value={d.port}>
                  {d.port} / {d.description}
                </option>
              ))}
            </select>
            <button onClick={() => scan((n) => n + 1)}>Refresh</button>
            <button
              className="primary"
              disabled={blocked || !hasPort || link?.state === "FAULT"}
              onClick={() => change(selection)}
            >
              Connect LSC-24CH
            </button>
          </div>
        )}
        <small>
          {armed || link?.busy
            ? "Stop and disarm before switching."
            : link?.connected
              ? "Serial port open. Confirm controller identity before testing."
              : "Ports refresh automatically. Select the controller by its COM port."}
        </small>
        {link?.connected && !ports.some((p) => p.port === link.port) && (
          <p role="alert">
            Port missing from scan. Stop and disconnect before reconnecting.
          </p>
        )}
        <output role="status">{message || link?.error}</output>
      </section>
    </div>
  );
}
