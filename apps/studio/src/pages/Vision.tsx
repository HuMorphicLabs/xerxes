import { useState, useEffect, useRef } from "react";
import { classify, distance, type Sample } from "./scene";
import "./studio.css";

export function Vision() {
  const video = useRef<HTMLVideoElement>(null);
  const [on, toggle] = useState(false),
    [device, select] = useState("");
  const [devices, list] = useState<MediaDeviceInfo[]>([]);
  const [error, report] = useState("");
  const [frame, update] = useState<Uint8ClampedArray>();
  const [change, movement] = useState(0);
  const [label, edit] = useState("");
  const [samples, train] = useState<Sample[]>([]);
  const counts = new Map<string, number>();
  for (const sample of samples)
    counts.set(sample.label, (counts.get(sample.label) ?? 0) + 1);
  const trained = counts.size >= 2 && [...counts.values()].every((n) => n >= 3);
  const receiving = Boolean(frame);
  useEffect(() => {
    const media = navigator.mediaDevices;
    if (!media?.enumerateDevices) return;
    let alive = true;
    function scan() {
      void media
        .enumerateDevices()
        .then((all) => {
          if (alive)
            list(all.filter((d) => d.kind === "videoinput" && d.deviceId));
        })
        .catch(() => {
          if (alive) list([]);
        });
    }
    scan();
    media.addEventListener?.("devicechange", scan);
    return () => {
      alive = false;
      media.removeEventListener?.("devicechange", scan);
    };
  }, [receiving]);
  useEffect(() => {
    if (!on) return;
    const player = video.current!;
    let active = true,
      stream: MediaStream | undefined,
      timer: number;
    function fail(e: unknown) {
      if (active) {
        report(String(e));
        toggle(false);
      }
    }
    async function start() {
      if (!navigator.mediaDevices?.getUserMedia)
        throw Error(
          "Camera access requires localhost or HTTPS and browser permission.",
        );
      const canvas = document.createElement("canvas");
      canvas.width = 24;
      canvas.height = 18;
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      if (!ctx) throw Error("Camera analysis unavailable");
      stream = await navigator.mediaDevices.getUserMedia({
        video: device ? { deviceId: { exact: device } } : true,
        audio: false,
      });
      if (!active) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      stream
        .getVideoTracks()[0]
        ?.addEventListener("ended", () => fail("Camera disconnected"));
      player.srcObject = stream;
      await player.play();
      if (!active) return;
      let last: Uint8ClampedArray | undefined;
      timer = window.setInterval(() => {
        if (player.readyState < 2) return;
        try {
          ctx.drawImage(player, 0, 0, 24, 18);
          const pixels = ctx.getImageData(0, 0, 24, 18).data;
          movement(last ? distance(last, pixels) : 0);
          last = pixels;
          update(pixels);
        } catch (e) {
          fail(e);
        }
      }, 200);
    }
    void start().catch(fail);
    return () => {
      active = false;
      window.clearInterval(timer);
      stream?.getTracks().forEach((t) => t.stop());
      player.srcObject = null;
      update(undefined);
      movement(0);
    };
  }, [on, device]);
  return (
    <div className="workbench">
      <header>
        <h1>AI & Vision</h1>
        <select
          aria-label="Camera"
          value={device}
          disabled={on}
          onChange={(e) => select(e.target.value)}
        >
          <option value="">Default camera</option>
          {devices.map((d, i) => (
            <option key={d.deviceId} value={d.deviceId}>
              {d.label || "Camera " + (i + 1)}
            </option>
          ))}
        </select>
        <button
          className="primary"
          onClick={() => {
            report("");
            toggle(!on);
          }}
        >
          {on ? "Stop camera" : "Start camera"}
        </button>
      </header>
      {error && <p role="alert">{error}</p>}
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <section className="panel min-w-0">
          <header>
            <h2>Camera preview</h2>
            <span>{frame ? "Live" : on ? "Requesting camera" : "Off"}</span>
          </header>
          <video
            muted
            playsInline
            ref={video}
            className="aspect-video w-full max-h-[50vh] rounded-xl bg-black object-contain"
          />
          <p>Frame change · {(100 * change).toFixed(1)}%</p>
          <progress className="w-full" value={change} max={1} />
        </section>
        <section className="panel min-w-0">
          <h2>Teach a scene</h2>
          <p>
            Keep the camera fixed. Enter a label and capture at least three
            examples. Repeat with a second label, such as an empty desk and a
            desk with a cup.
          </p>
          <input
            aria-label="Scene label"
            placeholder="Scene label"
            maxLength={32}
            value={label}
            onChange={(e) => edit(e.target.value)}
          />
          <button
            disabled={!frame || !label.trim() || samples.length >= 120}
            onClick={() => {
              if (frame) {
                train([...samples, { label: label.trim(), pixels: frame }]);
              }
            }}
          >
            Capture sample
          </button>
          <p>{samples.length} / 120 samples</p>
          {[...counts].map(([name, n]) => (
            <p key={name} className="break-words">
              {name} · {n}
            </p>
          ))}
          <button disabled={!samples.length} onClick={() => train([])}>
            Clear training
          </button>
          <h2>Closest scene</h2>
          <strong>
            {!trained
              ? "Needs examples"
              : frame
                ? classify(frame, samples)
                : "Waiting for video"}
          </strong>
          <p>
            This local three-neighbor classifier compares colors and layout. It
            can mislabel unfamiliar scenes. It never controls the robot.
          </p>
        </section>
      </div>
      <small>
        Browser camera only. Samples stay in memory until cleared or you leave
        this tab.
      </small>
    </div>
  );
}
