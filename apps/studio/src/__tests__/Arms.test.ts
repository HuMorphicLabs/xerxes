import { expect, it } from "vitest";
import {
  armPulse,
  armTrack,
  armHome,
  boundedPreview,
  links,
} from "@/pages/arms";
import { jointName } from "@/pages/rig";
import presets from "@/pages/webots.json";
import type { Catalog, Motion } from "@/pages/motion";
const data = {
  simulated: false,
  channels: {},
  entries: {
    right_shoulder_pitch: {
      official_id: "R_SHO_PIT",
      angles_deg: [49, 135, 226],
      directions: ["BW", "DW", "FW"],
      home_pulse_us: 1500,
      neutral_pulse_us: 1500,
      min_pulse_us: 500,
      max_pulse_us: 2500,
      offset_deg: null,
      verified: false,
    },
    right_shoulder_roll: {
      official_id: "R_SHO_ROL",
      angles_deg: [52, 135, 222],
      directions: ["DW", "RT", "UP"],
      home_pulse_us: 1500,
      neutral_pulse_us: 2060,
      min_pulse_us: 1500,
      max_pulse_us: 2500,
      offset_deg: null,
      verified: false,
    },
    right_elbow_pitch: {
      official_id: "R_ELB_PIT",
      angles_deg: [2, 85, 165],
      directions: ["UP", "RT", "DW"],
      home_pulse_us: 1500,
      neutral_pulse_us: 1500,
      min_pulse_us: 500,
      max_pulse_us: 2500,
      offset_deg: null,
      verified: false,
    },
    left_shoulder_pitch: {
      official_id: "L_SHO_PIT",
      angles_deg: [45, 135, 225],
      directions: ["FW", "DW", "BW"],
      home_pulse_us: 1500,
      neutral_pulse_us: 1500,
      min_pulse_us: 500,
      max_pulse_us: 2500,
      offset_deg: null,
      verified: false,
    },
    left_shoulder_roll: {
      official_id: "L_SHO_ROL",
      angles_deg: [50, 135, 222],
      directions: ["UP", "LT", "DW"],
      home_pulse_us: 2220,
      neutral_pulse_us: 1620,
      min_pulse_us: 500,
      max_pulse_us: 2220,
      offset_deg: null,
      verified: false,
    },
    left_elbow_pitch: {
      official_id: "L_ELB_PIT",
      angles_deg: [2, 90, 168],
      directions: ["DW", "LT", "UP"],
      home_pulse_us: 1500,
      neutral_pulse_us: 1500,
      min_pulse_us: 500,
      max_pulse_us: 2500,
      offset_deg: null,
      verified: false,
    },
  },
} as unknown as Catalog;
it("maps all actions and reproduces both supplied anchors", () => {
  const names = links.map((link) => jointName(link, false));
  const home = armHome(data).frames[0]!.pose;
  expect(names.map((k) => armPulse(data, k, home[k]!))).toEqual([
    1500, 1500, 1500, 1500, 2220, 1500,
  ]);
  expect(names.map((k) => armPulse(data, k, 0))).toEqual([
    1500, 2060, 1500, 1500, 1620, 1500,
  ]);
  for (const [name, sequence] of Object.entries(presets)) {
    const m: Motion = {
      version: 1,
      name,
      source: "webots",
      frames: sequence.map((f) => ({ ...f, curve: "smooth" })),
    };
    const { draft } = armTrack(boundedPreview(m, data).preview, data);
    if (name === "Standing") expect(draft.frames[0]!.pose).toEqual(home);
    for (const f of draft.frames) {
      expect(Object.keys(f.pose)).toHaveLength(6);
      for (const k of names)
        expect(armPulse(data, k, f.pose[k]!)).toBeDefined();
    }
  }
});
