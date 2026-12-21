import type { Pose, Frame } from "./motion";

// Studio offsets are relative to the calibrated T-pose. Webots uses arms down at zero.
const names: Record<string, string> = {
  sho_pit: "shoulder_pitch",
  sho_rol: "shoulder_roll",
  elb_pit: "elbow_pitch",
  hip_yaw: "hip_yaw",
  hip_rol: "hip_roll",
  hip_pit: "hip_pitch",
  kne_pit: "knee_pitch",
  ank_pit: "ankle_pitch",
  ank_rol: "ankle_roll",
};
export function jointName(name: string, sim: boolean) {
  if (name === "head" && !sim) return "neck_yaw";
  if (name === "pelvis" || name === "head") name = "c_wst_yaw";
  if (sim) return name;
  if (name === "c_wst_yaw") return "waist_yaw";
  return (name.startsWith("l_") ? "left_" : "right_") + names[name.slice(2)];
}
export function degrees(name: string, pose: Pose, sim: boolean) {
  const q = pose[jointName(name, sim)] ?? 0;
  if (sim) return q;
  const sign = name.startsWith("l_") ? 1 : -1;
  switch (name.slice(2)) {
    case "sho_rol":
      // Workbook roll endpoints are left +87 and right -83 at arms down.
      return (q * 90) / (sign === 1 ? 87 : 83) - 90 * sign;
    case "sho_pit":
    case "kne_pit":
    case "ank_pit":
    case "ank_rol":
      return sign * q;
    case "hip_pit":
      return -sign * q;
    case "hip_yaw":
    case "hip_rol":
    case "wst_yaw":
      return -q;
    default:
      return q;
  }
}
// Pose files have no Webots supervisor trajectory. Approximate global pitch
// from planted feet and the phases in controllers/walk/exercise.py.
export function rootPitch(frames: Frame[], i: number): number {
  const frame = frames[i];
  if (!frame)
    return frames[0]?.label === "tuck"
      ? -90
      : frames[0]?.label === "open_arms"
        ? 90
        : 0;
  const { pose, label } = frame;
  switch (label) {
    case "start_fold":
    case "fold":
    case "reach":
    case "lower_palms":
    case "plant_palms":
    case "load_arms":
    case "unfold":
    case "land":
      return -(
        (pose.l_hip_pit ?? 0) +
        (pose.l_kne_pit ?? 0) +
        (pose.l_ank_pit ?? 0)
      );
    case "shift_over_palms":
      return 83;
    case "raise_hips":
      return 135;
    case "extend_legs":
    case "inverted_balance":
      return 180;
    case "lower_legs":
      return 150;
    case "reach_floor":
      return 108;
    case "extend_to_plank":
    case "plank":
    case "lower":
    case "bottom":
    case "press":
      return frames.some((f) => f.label === "plank") ? 84 : 0;
    case "tuck":
      return i === 0 ? -90 : 75;
    case "roll_to_front":
      return 0;
    case "finish_roll":
    case "release":
    case "settle_prone":
    case "open_arms":
    case "reach_forward":
    case "brace":
      return 90;
    case "press_chest_up":
    case "support_on_palms":
    case "draw_feet_under_hips":
    case "load_feet":
      return 75;
    default:
      return 0;
  }
}
