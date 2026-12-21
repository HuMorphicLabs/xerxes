import {
  StatusResponseSchema,
  TelemetryFrameSchema,
  type StatusResponse,
} from "@/types/telemetry";
import { useStudioStore } from "@/stores/studioStore";

function resolveWsUrl(path: string): string {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}${path}`;
}

export async function fetchRuntimeStatus(): Promise<StatusResponse> {
  const started = performance.now();
  const res = await fetch("/api/v1/status");
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} querying /api/v1/status`);
  }
  const rtt = Math.round(performance.now() - started);
  useStudioStore.getState().setLatencyMs(rtt);
  const json: unknown = await res.json();
  return StatusResponseSchema.parse(json);
}

export async function postSafetyAction(
  action: "arm" | "disarm" | "stop",
): Promise<{ robot_state: string; armed: boolean; message: string }> {
  const body =
    action === "stop"
      ? JSON.stringify({
          mode: "software_stop",
          reason: "Xerxes Studio operator stop",
        })
      : undefined;

  const res = await fetch(`/api/v1/safety/${action}`, {
    method: "POST",
    headers: {
      ...(body ? { "Content-Type": "application/json" } : {}),
      ...(sessionStorage.getItem("xerxes.token")
        ? { Authorization: "Bearer " + sessionStorage.getItem("xerxes.token") }
        : {}),
    },
    body,
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(
      errText || `Safety action '${action}' failed (${res.status})`,
    );
  }
  return (await res.json()) as {
    robot_state: string;
    armed: boolean;
    message: string;
  };
}

export function startTelemetrySockets(): () => void {
  let stopped = false;
  let telemetryWs: WebSocket | null = null;
  let eventsWs: WebSocket | null = null;
  let logsWs: WebSocket | null = null;
  let reconnectTimer: number | null = null;

  const connectTelemetry = () => {
    if (stopped) return;
    useStudioStore.getState().setConnectionStatus("connecting");
    telemetryWs = new WebSocket(resolveWsUrl("/ws/telemetry"));

    telemetryWs.onopen = () => {
      useStudioStore.getState().setConnectionStatus("connected");
    };

    telemetryWs.onmessage = (event) => {
      if (typeof event.data !== "string") return;
      try {
        const parsed: unknown = JSON.parse(event.data);
        const result = TelemetryFrameSchema.safeParse(parsed);
        if (result.success) {
          useStudioStore.getState().applyTelemetry(result.data);
          const progress = (parsed as { playback?: { id: string; ms: number } })
            .playback;
          if (progress)
            window.dispatchEvent(
              new CustomEvent("xerxes-playback", { detail: progress }),
            );
        }
      } catch {
        // Ignore malformed non-telemetry frames
      }
    };

    telemetryWs.onclose = () => {
      useStudioStore.getState().setConnectionStatus("disconnected");
      if (!stopped) {
        reconnectTimer = window.setTimeout(connectTelemetry, 2000);
      }
    };
  };

  const connectEvents = () => {
    if (stopped) return;
    eventsWs = new WebSocket(resolveWsUrl("/ws/events"));
    eventsWs.onmessage = (event) => {
      if (typeof event.data !== "string") return;
      try {
        const data = JSON.parse(event.data) as {
          sequence?: number;
          timestamp_utc?: string;
          category?: string;
          severity?: string;
          message?: string;
        };
        if (data.category && data.message) {
          useStudioStore.getState().pushEvent({
            sequence: data.sequence ?? 0,
            timestamp_utc: data.timestamp_utc ?? "",
            category: data.category,
            severity: data.severity ?? "info",
            message: data.message,
          });
        }
      } catch {
        // Ignore malformed event frames
      }
    };
  };

  const connectLogs = () => {
    if (stopped) return;
    logsWs = new WebSocket(resolveWsUrl("/ws/logs"));
    logsWs.onmessage = (event) => {
      if (typeof event.data !== "string") return;
      try {
        const data = JSON.parse(event.data) as {
          type?: string;
          sequence?: number;
          timestamp_utc?: string;
          level?: string;
          logger?: string;
          event?: string;
        };
        if (data.type === "heartbeat") return;
        if (data.event !== undefined) {
          useStudioStore.getState().pushLog({
            sequence: data.sequence ?? 0,
            timestamp_utc: data.timestamp_utc ?? "",
            level: data.level ?? "INFO",
            logger: data.logger ?? "xerxes",
            event: data.event,
          });
        }
      } catch {
        // Ignore malformed log frames
      }
    };
  };

  connectTelemetry();
  connectEvents();
  connectLogs();

  return () => {
    stopped = true;
    if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
    telemetryWs?.close();
    eventsWs?.close();
    logsWs?.close();
  };
}
