import { useEffect, useRef, useState } from "react";
import type { Pose } from "./motion";
import type { Viewer } from "./viewer";

export interface Preview {
  pose: Pose;
  webots: boolean;
  selected: string;
  choose: (name: string) => void;
  pitch: number;
}
export function RobotView(props: Preview) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const api = useRef<Viewer | null>(null);
  const current = useRef(props);
  const [message, setMessage] = useState("Loading Xerxes v.72…");
  const [hover, setHover] = useState("");
  const [pins, setPins] = useState(true);
  const [retry, reload] = useState(0);
  useEffect(() => {
    current.current = props;
    api.current?.update(props, pins);
  }, [props, pins]);
  useEffect(() => {
    const controller = new AbortController();
    const element = canvas.current!;
    if (!window.ResizeObserver) return;
    setMessage("Loading Xerxes v.72…");
    Promise.all([
      import("./viewer"),
      fetch("/xerxes-v72.bin", { signal: controller.signal }).then((r) => {
        if (!r.ok) throw Error("Model missing");
        return r.arrayBuffer();
      }),
    ])
      .then(([module, data]) => {
        if (controller.signal.aborted) return;
        api.current = module.createViewer(element, data, setHover);
        api.current.update(current.current, true);
        setPins(true);
        setMessage("");
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setMessage("Could not open the 3D model. Check WebGL and reload.");
      });
    return () => {
      controller.abort();
      api.current?.dispose();
      api.current = null;
    };
  }, [retry]);
  return (
    <div className="model">
      <div className="viewport">
        <canvas ref={canvas} aria-label="Xerxes v.72 interactive 3D model" />
        {message && (
          <div role="status">
            {message}
            {message.startsWith("Could") && (
              <button onClick={() => reload(retry + 1)}>Retry</button>
            )}
          </div>
        )}
        <span>
          {(hover || props.selected).replaceAll("_", " ")} ·{" "}
          {(props.pose[hover || props.selected] ?? 0).toFixed(1)}°
        </span>
      </div>
      <div className="camera">
        <button onClick={() => api.current?.reset()}>Reset view</button>
        <button aria-pressed={pins} onClick={() => setPins(!pins)}>
          Joints
        </button>
        <button aria-label="Zoom out" onClick={() => api.current?.zoom(0.8)}>
          −
        </button>
        <button aria-label="Zoom in" onClick={() => api.current?.zoom(1.25)}>
          +
        </button>
      </div>
      <small>Drag to orbit · Scroll to zoom · Select a joint or link</small>
      <small>
        Xerxes v.72 ·{" "}
        {props.webots
          ? "Estimated body orientation"
          : "Approximate neck rotation"}
      </small>
    </div>
  );
}
