import type { Catalog, Motion, Pose } from "./motion";
import { degrees, jointName } from "./rig";

export const links = [
  "r_sho_pit",
  "r_sho_rol",
  "r_elb_pit",
  "l_sho_pit",
  "l_sho_rol",
  "l_elb_pit",
];

// Invert the same axis conventions used by the 3D viewer. Keep PWM polarity
// independent of the Webots coordinate system.
export function armTrack(doc: Motion, data: Catalog) {
  const limited = new Set<string>();
  const frames = doc.frames.map((frame) => {
    const pose: Pose = {};
    for (const link of links) {
      const key = jointName(link, false);
      const value = frame.pose[link];
      if (value === undefined) continue;
      const limits = data.entries[key]?.angles_deg;
      if (!limits) throw Error("Missing arm limits for " + key);
      const [lo, zero, hi] = limits;
      const origin = degrees(link, {}, false);
      const sign = degrees(link, { [key]: 1 }, false) - origin;
      const offset = link.endsWith("sho_rol")
        ? ((value - origin) * (link.startsWith("l_") ? hi - zero : lo - zero)) /
          -origin
        : (value - origin) / sign;
      pose[key] = offset === 0 ? 0 : Math.max(lo - zero, Math.min(hi - zero, offset));
      if (pose[key] !== offset) limited.add(key);
    }
    return { ...frame, pose };
  });
  const draft: Motion = {
    ...doc,
    name: doc.name.slice(0, 72) + " · arms",
    source: "studio",
    frames,
  };
  return { draft, limited: [...limited] };
}

export function armPulse(data: Catalog, key: string, offset: number) {
  const row = data.entries[key];
  if (
    !row?.angles_deg ||
    !row.min_pulse_us ||
    !row.neutral_pulse_us ||
    !row.max_pulse_us
  )
    return;
  const [lo, zero, hi] = row.angles_deg;
  const mid = row.neutral_pulse_us;
  if (offset < lo - zero || offset > hi - zero) return;
  const slope =
    offset < 0
      ? (mid - row.min_pulse_us) / (zero - lo)
      : (row.max_pulse_us - mid) / (hi - zero);
  return Math.round(mid + offset * slope);
}

export function armHome(data: Catalog): Motion {
  const pose: Pose = {};
  for (const link of links) {
    const key = jointName(link, false);
    const row = data.entries[key];
    if (!row?.angles_deg || !row.home_pulse_us)
      throw Error("Missing Home for " + key);
    const [lo, zero, hi] = row.angles_deg;
    pose[key] =
      link === "l_sho_rol" ? hi - zero : link === "r_sho_rol" ? lo - zero : 0;
  }
  return {
    version: 1,
    name: "Arm Home",
    source: "studio",
    frames: [{ ms: 1500, curve: "linear", label: "Home", pose }],
  };
}

export function boundedPreview(doc: Motion, data: Catalog) {
  const { draft, limited } = armTrack(doc, data);
  const frames = doc.frames.map((f, i) => {
    const pose = { ...f.pose };
    for (const link of links)
      if (link in pose)
        pose[link] = degrees(link, draft.frames[i]!.pose, false);
    return { ...f, pose };
  });
  return { preview: { ...doc, frames }, limited };
}
