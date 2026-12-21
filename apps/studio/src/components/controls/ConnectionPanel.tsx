import { useState } from "react";
import { useStudioStore } from "@/stores/studioStore";

import {useSerial,read} from "./useSerial";
export function ConnectionPanel() {
  const {link,ports,problem,open,label,refresh}=useSerial();
  const [selection, select] = useState("");
  const [pending, setPending] = useState(false);
  const [message, show] = useState("");
  const armed = useStudioStore((s) => s.armed);
  async function change(port: string | null) {
    if (
      port &&
      !window.confirm(
        "Open " +
          (port.startsWith("hid:")?"Hiwonder USB HID 0483:5750":port) +
          " for this LSC-24CH session? Motion will start disarmed.",
      )
    )
      return;
    setPending(true);
    show("");
    const token = sessionStorage.getItem("xerxes.token");
    try {
      await read("connection", {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: "Bearer " + token } : {}),
        },
        body: JSON.stringify({ port }),
      });
      await refresh();
      select("");
      window.dispatchEvent(new Event("xerxes-connection"));
    } catch (e) {
      show(String(e));
    } finally {
      setPending(false);
    }
  }
  const blocked = armed || pending || !link || link.busy;
  const hid=ports.filter(p=>p.kind==="hid");
  const target=(ports.some(p=>p.port===selection)?selection:"") || (hid.length===1?hid[0]!.port:"");
  const hasPort = ports.some((p) => p.port === target);
  return (
    <div className="workbench">
      <section className="panel">
        <header>
          <h1>Robot connection</h1>
          <span
            className={open ? "text-emerald-400" : "text-blue-300"}
          >
            {!link
              ? label
              : link.connected && !open ? label : open
                ? link.port?.startsWith("hid:")?"LSC-24CH / USB HID / 0483:5750":"LSC-24CH / " + link.port + " / 9600 baud"
                : "Controller disconnected"}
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
              aria-label="LSC device"
              value={hasPort ? target : ""}
              onChange={(e) => select(e.target.value)}
            >
              <option value="">
                {ports.length
                  ? "Choose a USB HID device or COM port"
                  : problem ? "USB detected · HID unavailable" : "No HID devices or serial ports detected"}
              </option>
              {ports.map((d) => (
                <option key={d.port} value={d.port}>
                  {d.kind==="hid"?d.description+" · "+d.port.slice(-6):d.port+" / "+d.description}
                </option>
              ))}
            </select>
            <button onClick={() => refresh()}>Refresh</button>
            <button
              className="primary"
              disabled={blocked || !hasPort || link?.state === "FAULT"}
              onClick={() => change(target)}
            >
              Connect LSC-24CH
            </button>
          </div>
        )}
        {problem && <p role="alert" className="text-amber-400">{problem}. Unplug USB for 10 seconds, then reconnect directly to another USB port using a data cable. If the error persists, check Device Manager. Discovery refreshes automatically.</p>}
        <small>
          {armed || link?.busy
            ? "Stop and disarm before switching."
            : link?.connected
              ? link.port?.startsWith("hid:")?"Hiwonder HID interface open. Keep disarmed for individual calibration tests.":"Confirm the adapter belongs to the LSC-24CH. An open serial port cannot verify board identity."
              : problem ? null : "Connect the Hiwonder USB cable and click Connect LSC-24CH. HID 0483:5750 is preferred. No COM port required."}
        </small>
        {link?.connected && !ports.some((p) => p.port === link.port) && (
          <p role="alert">
            Port missing from scan. Stop and disconnect before reconnecting.
          </p>
        )}
        <output role="status">{message || link?.error} {link?.state==="FAULT" && "Tests locked. Check USB and controller power, then disconnect and reconnect. Check the servo position before testing again."}</output>
      </section>
    </div>
  );
}
