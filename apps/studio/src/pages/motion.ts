import { useQuery } from "@tanstack/react-query";
import { z } from "zod";
export type Row = {
  channel: number | null;
  min_pulse_us: number | null;
  neutral_pulse_us: number | null;
  max_pulse_us: number | null;
  verified: boolean;
};
export type Entry = Row & {
  home_pulse_us?: number | null;
  official_id: string | null;
  directions: string[] | null;
  angles_deg: [number, number, number] | null;
  mix: number[] | null;
};
export type Catalog = {
  entries: Record<string, Entry>;
  channels: Record<string, number | null>;
  simulated: boolean;
};
export type Pose = Record<string, number>;
export const documentSchema = z.object({
  version: z.literal(1),
  name: z.string().trim().min(1).max(80),
  source: z.enum(["studio", "webots"]),
  frames: z
    .array(
      z.object({
        ms: z.number().int().min(100).max(30000),
        pose: z.record(z.number().finite()),
        label: z.string().max(80),
        curve: z.enum(["linear", "smooth"]),
      }),
    )
    .min(1)
    .max(100),
});
export type Motion = z.infer<typeof documentSchema>;
export type Frame = Motion["frames"][number];
const owner = globalThis.crypto?.randomUUID?.() ?? String(Date.now());
let sequence = 0;
export function envelope(command: string) {
  return {
    owner_id: owner,
    sequence: ++sequence,
    sent_timestamp_ms: Date.now(),
    command,
  };
}
export async function request(path = "", body?: unknown, method = "POST") {
  const token = sessionStorage.getItem("xerxes.token");
  const response = await fetch("/api/v1/motion" + path, {
    method: body ? method : "GET",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    body: JSON.stringify(body),
  });
  const result = await response.json();
  if (response.status === 409) {
    const reason = String(result.detail ?? "Command declined");
    if (/Control owned|ownership currently held/.test(reason))
      throw Error(
        "Another Studio session controls the robot. Stop sending commands there and wait 15 seconds before retrying.",
      );
    throw Error(reason);
  }
  if (!response.ok)
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : (result.detail?.[0]?.msg ?? "Request failed"),
    );
  return result;
}
export function useCatalog() {
  return useQuery<Catalog>({
    queryKey: ["motion"],
    queryFn: () => request(),
    refetchOnWindowFocus: false,
  });
}
export function absolute(pose: Pose, data: Catalog) {
  const result: Pose = {};
  for (const [key, offset] of Object.entries(pose)) {
    if (key === "neck_pitch" || key === "neck_roll") {
      result[key] = offset;
      continue;
    }
    const entry = data.entries[key];
    if (!entry?.official_id || !entry.angles_deg)
      throw Error("Unknown joint " + key);
    const [low, zero, high] = entry.angles_deg;
    if (offset + zero < low || offset + zero > high)
      throw Error(key + " outside travel");
    result[key] = offset + zero;
  }
  return result;
}
