import { absolute, type Catalog, type Motion, type Pose } from "./motion";
import { degrees, jointName, rootPitch } from "./rig";

// Convert only joint motion. Supervisor rotations have no servo equivalent.
export function robotFrames(
  doc: Motion,
  data: Catalog,
  hid: boolean,
  selected?: string[],
) {
  return doc.frames.map((frame, i) => {
    const pose: Pose = {};
    if (doc.source === "webots") {
      if (
        !selected &&
        (rootPitch(doc.frames, i) !== 0 ||
          (i === 0 && rootPitch(doc.frames, -1) !== 0))
      )
        throw Error(
          "This animation uses simulated body rotation. Use Copy arm motion for an arms-only draft.",
        );
      for (const [link, angle] of Object.entries(frame.pose)) {
        const key = jointName(link, false);
        if (selected && !selected.includes(key)) continue;
        const origin = degrees(link, {}, false);
        const unit = degrees(link, { [key]: 1 }, false) - origin;
        const offset = Math.round(((angle - origin) / unit) * 1e8) / 1e8;
        if (
          !Number.isFinite(offset) ||
          Math.abs(degrees(link, { [key]: offset }, false) - angle) > 1e-6
        )
          throw Error("Cannot reproduce " + link);
        pose[key] = offset;
      }
    } else
      for (const [k, v] of Object.entries(frame.pose))
        if (!selected || selected.includes(k)) pose[k] = v;
    const count = Object.keys(pose).length;
    if (!count && !selected)
      throw Error("Add a joint target to frame " + (i + 1) + ".");
    if (hid && count > 19)
      throw Error(
        "USB HID allows 19 targets per frame. Reduce frame " + (i + 1) + ".",
      );
    try {
      absolute(pose, data);
    } catch (e) {
      throw Error(
        "Frame " +
          (i + 1) +
          " · " +
          (e instanceof Error ? e.message : String(e)),
      );
    }
    return { ...frame, pose };
  });
}
