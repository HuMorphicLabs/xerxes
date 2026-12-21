import { Neck } from "./Neck";
import { useSerial } from "@/components/controls/useSerial";
import { ConnectionPanel } from "@/components/controls/ConnectionPanel";
import { useEffect, useState } from "react";
import { useStudioStore } from "@/stores/studioStore";
import { useQueryClient } from "@tanstack/react-query";
import {
  useCatalog,
  request,
  envelope,
  type Row,
  type Catalog,
} from "./motion";
import "./studio.css";
export function Calibration() {
  const { data, error } = useCatalog();
  return data ? (
    <>
      <ConnectionPanel />
      <Neck />
      <Bench data={data} />
    </>
  ) : (
    <p>{error?.message ?? "Loading calibration..."}</p>
  );
}
const fields = [
  "channel",
  "min_pulse_us",
  "neutral_pulse_us",
  "max_pulse_us",
] as const;
function Bench({ data }: { data: Catalog }) {
  const client = useQueryClient();
  const armed = useStudioStore((s) => s.armed);
  const serial = useSerial();
  const ready =
    useStudioStore(
      (s) =>
        serial.open &&
        s.connectionStatus === "connected" &&
        s.robotState === "DISARMED" &&
        s.backend === "lsc24",
    ) && !data.simulated;
  const [rows, setRows] = useState<Record<string, Row>>(() =>
    Object.fromEntries(
      Object.entries(data.entries).map(([name, e]) => [
        name,
        {
          channel: data.channels[name] ?? null,
          min_pulse_us: e.min_pulse_us,
          neutral_pulse_us: e.neutral_pulse_us,
          max_pulse_us: e.max_pulse_us,
          verified: e.verified,
        },
      ]),
    ),
  );
  const [dirty, edit] = useState<Set<string>>(new Set()),
    [busy, setBusy] = useState(false),
    [msg, status] = useState("");
  const [filter, selectFilter] = useState("All");
  const [search, query] = useState("");
  const [pulse, setPulse] = useState<Record<string, number>>({});
  function update(name: string, row: Row) {
    setRows({ ...rows, [name]: row });
    edit(new Set(dirty).add(name));
    if (
      rows[name]?.neutral_pulse_us !== row.neutral_pulse_us ||
      rows[name]?.channel !== row.channel
    ) {
      const next = { ...pulse };
      delete next[name];
      setPulse(next);
    }
    status("Unsaved calibration");
  }
  async function saveRow(name: string) {
    setBusy(true);
    try {
      const saved = await request("/calibration/" + name, rows[name], "PUT");
      client.setQueryData(["motion"], saved);
      const next = new Set(dirty);
      next.delete(name);
      edit(next);
      status(
        name +
          " saved" +
          (rows[name]?.verified ? " and verified" : " as a draft"),
      );
    } catch (e) {
      status(String(e));
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    function clearTestStatus() {
      status("");
    }
    window.addEventListener("xerxes-connection", clearTestStatus);
    return () =>
      window.removeEventListener("xerxes-connection", clearTestStatus);
  }, []);
  async function run(name?: string) {
    setBusy(true);
    try {
      if (!name) {
        const saved = await request("/calibration", { rows }, "PUT");
        client.setQueryData(["motion"], saved);
        edit(new Set());
        status("Saved to the runtime configuration");
        setPulse({});
      } else {
        const row = rows[name]!,
          value = pulse[name] ?? row.neutral_pulse_us;
        if (
          !row.channel ||
          !row.min_pulse_us ||
          !row.neutral_pulse_us ||
          !row.max_pulse_us ||
          !(
            row.min_pulse_us < row.neutral_pulse_us &&
            row.neutral_pulse_us < row.max_pulse_us
          ) ||
          !value ||
          value < row.min_pulse_us ||
          value > row.max_pulse_us
        )
          throw Error(
            "Enter channel, ordered PWM anchors and a pulse inside the limits.",
          );
        if (
          Object.entries(rows).some(
            ([other, r]) => other !== name && r.channel === row.channel,
          )
        )
          throw Error("Choose a unique LSC channel.");
        if (
          !ready ||
          !confirm(
            "Move only " +
              name +
              " on LSC " +
              row.channel +
              " to " +
              value +
              " us? Support the robot and disconnect coupled linkages first.",
          )
        )
          return;
        const fresh = await serial.refresh();
        const link = fresh.data?.link;
        if (
          fresh.isError ||
          !link?.connected ||
          link.port !== serial.link?.port ||
          !fresh.data?.ports.some((d) => d.port === link.port)
        )
          throw Error(
            "Controller unavailable. Reconnect the LSC before testing.",
          );
        if (link.state !== "DISARMED" || link.busy)
          throw Error("Disarm and wait for the previous command to finish.");
        const response = await request("/bench", {
          ...envelope("test-one-channel"),
          row,
          physical: true,
          actuator: name,
          pulse: value,
        });
        status(name + " · " + response.pulse + " µs · " + "sent");
      }
    } catch (e) {
      status(String(e));
    } finally {
      setBusy(false);
      void serial.refresh();
    }
  }
  const matches = Object.entries(rows).filter(
    ([name, row]) =>
      (name + " " + data.entries[name]?.official_id)
        .replaceAll("_", " ")
        .toLowerCase()
        .includes(search.trim().replaceAll("_", " ").toLowerCase()) &&
      (filter === "All" ||
        (filter === "Edited"
          ? dirty.has(name)
          : filter === "Verified"
            ? row.verified
            : !row.verified)),
  );
  return (
    <div className="workbench calibration">
      <header>
        <h1>Servo calibration</h1>
        <span>
          {ready
            ? "Ready for individual tests"
            : armed
              ? "Disarm in the top bar before testing"
              : !serial.open
                ? "Reconnect the LSC to test"
                : "Tests locked"}{" "}
          · {Object.values(rows).filter((r) => r.verified).length}/22 verified
        </span>
        <button
          className="primary"
          disabled={busy || armed || !dirty.size}
          onClick={() => run()}
        >
          Save calibration
        </button>
      </header>
      <p>
        Keep motion disarmed. Enter one channel and its provisional PWM range.
        Test starts at neutral. Confirm the pulse, check Verified after
        inspection, then Save row. Isolate linked neck servos before individual
        tests.
      </p>
      <label>
        Control token (if configured){" "}
        <input
          type="password"
          autoComplete="off"
          defaultValue={sessionStorage.getItem("xerxes.token") ?? ""}
          onChange={(e) =>
            sessionStorage.setItem("xerxes.token", e.target.value)
          }
        />
      </label>
      <output role="status">{msg}</output>
      <div className="actuators">
        <div className="strip">
          <h2>Actuators · {matches.length}</h2>
          <input
            type="search"
            placeholder="Find actuator"
            aria-label="Find actuator"
            value={search}
            onChange={(e) => query(e.target.value)}
          />
          {["All", "Pending", "Verified", "Edited"].map((t) => (
            <button
              key={t}
              aria-pressed={t === filter}
              onClick={() => selectFilter(t)}
            >
              {t}
            </button>
          ))}
        </div>
        {!matches.length && <p className="p-4">No matching actuators</p>}
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Actuator",
                  "LSC ID",
                  "Min",
                  "Neutral",
                  "Max",
                  "Verified",
                  "Test µs",
                  "",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {matches.map(([name, row]) => (
                <tr key={name}>
                  <td>
                    {data.entries[name]?.official_id ?? name}
                    {data.entries[name]?.home_pulse_us && (
                      <small>Home {data.entries[name]?.home_pulse_us} µs</small>
                    )}
                    <small>
                      {data.entries[name]?.angles_deg?.join(" / ")}
                      {data.entries[name]?.angles_deg ? "°" : "Linkage pending"}
                    </small>
                  </td>
                  {fields.map((key) => (
                    <td
                      key={key}
                      data-label={
                        key === "channel"
                          ? "LSC ID"
                          : {
                              min_pulse_us: "Min",
                              max_pulse_us: "Max",
                              neutral_pulse_us: "Neutral",
                            }[key] + " µs"
                      }
                    >
                      <input
                        type="number"
                        aria-label={name + " " + key}
                        min={key === "channel" ? 1 : 500}
                        max={key === "channel" ? 24 : 2500}
                        disabled={armed || busy}
                        value={row[key] ?? ""}
                        onChange={(e) =>
                          update(name, {
                            ...row,
                            [key]:
                              e.target.value === ""
                                ? null
                                : e.target.valueAsNumber,
                            verified: false,
                          })
                        }
                      />
                    </td>
                  ))}
                  <td data-label="Verified">
                    <input
                      type="checkbox"
                      aria-label={"Verify " + name}
                      disabled={armed || busy}
                      checked={row.verified}
                      onChange={(e) =>
                        update(name, { ...row, verified: e.target.checked })
                      }
                    />
                  </td>
                  <td data-label="Test µs">
                    <input
                      aria-label={"Pulse " + name}
                      type="number"
                      min={row.min_pulse_us ?? 500}
                      max={row.max_pulse_us ?? 2500}
                      value={pulse[name] ?? row.neutral_pulse_us ?? ""}
                      onChange={(e) =>
                        setPulse({ ...pulse, [name]: Number(e.target.value) })
                      }
                    />
                  </td>
                  <td>
                    <button
                      disabled={!ready || busy || armed || serial.link?.busy}
                      onClick={() => run(name)}
                    >
                      Test
                    </button>
                    <button
                      disabled={armed || busy || !dirty.has(name)}
                      onClick={() => saveRow(name)}
                    >
                      Save row
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
