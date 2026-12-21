import { robotFrames } from "@/pages/robotPlayback";
import type { Catalog, Motion } from "@/pages/motion";
import { describe, expect, it } from "vitest";
import rig from "@/pages/rig.json";
import presets from "@/pages/webots.json";
import { jointName, degrees, rootPitch } from "@/pages/rig";

describe("v.72 preview", () => {
  it("resolves every imported link and Webots action", () => {
    const nodes = new Set(["pelvis", "head"]);
    for (const link of rig.links) {
      expect(nodes.has(link.parent)).toBe(true);
      nodes.add(link.name);
      expect(Math.hypot(...link.axis)).toBeCloseTo(1);
    }
    expect(rig.links).toHaveLength(19);
    for (const part of rig.parts) {
      expect(nodes.has(part.name)).toBe(true);
      expect(part.indices % 3).toBe(0);
      expect(part.offset % 4).toBe(0);
    }
    const names = rig.links.map((link) => link.name).sort();
    for (const frames of Object.values(presets)) {
      for (const { pose } of frames) {
        expect(Object.keys(pose).sort()).toEqual(names);
        for (const name of names)
          expect(Number.isFinite(degrees(name, pose, true))).toBe(true);
      }
    }
  });
  it("keeps Webots and T-pose offsets separate", () => {
    expect(jointName("l_kne_pit", false)).toBe("left_knee_pitch");
    expect(degrees("l_sho_rol", {}, false)).toBe(-90);
    expect(degrees("r_sho_rol", {}, false)).toBe(90);
    expect(degrees("l_sho_rol", {}, true)).toBe(0);
    const frames = presets.Handstand.map((f) => ({
      ...f,
      curve: "smooth" as const,
    }));
    expect(
      rootPitch(
        frames,
        frames.findIndex((f) => f.label === "inverted_balance"),
      ),
    ).toBe(180);
    expect(rootPitch(frames, frames.length - 1)).toBe(0);
  });
});

it("reproduces standing joint angles and duration and rejects supervisor rotations", () => {
  const motion: Motion = {
    name: "Standing",
    source: "webots",
    version: 1,
    frames: presets.Standing.map((f) => ({ ...f, curve: "linear" })),
  };
  const entries = Object.fromEntries(
    Object.keys(motion.frames[0]!.pose).map((link) => [
      jointName(link, false),
      { official_id: link, angles_deg: [-180, 0, 180] },
    ]),
  );
  const data = {
    entries,
    channels: {},
    simulated: false,
  } as unknown as Catalog;
  const frame = robotFrames(motion, data, true)[0]!;
  expect(frame.ms).toBe(motion.frames[0]!.ms);
  for (const [link, value] of Object.entries(motion.frames[0]!.pose))
    expect(degrees(link, frame.pose, false)).toBeCloseTo(value);
  motion.frames[0]!.label = "inverted_balance";
  expect(() => robotFrames(motion, data, true)).toThrow(/body rotation/);
});

it("keeps selected tracks and empty frame timing", () => {
  const data = {
    entries: {
      right_shoulder_pitch: {
        official_id: "R_SHO_PIT",
        angles_deg: [49, 135, 226],
      },
    },
    channels: {},
    simulated: false,
  } as unknown as Catalog;
  const m: Motion = {
    name: "partial",
    source: "webots",
    version: 1,
    frames: [
      {
        label: "inverted_balance",
        ms: 700,
        pose: { r_sho_pit: -10, l_sho_pit: 90 },
        curve: "linear",
      },
      { label: "wait", ms: 300, pose: { l_sho_pit: 40 }, curve: "linear" },
    ],
  };
  const frames = robotFrames(m, data, true, ["right_shoulder_pitch"]);
  expect(frames.map((f) => f.pose)).toEqual([{ right_shoulder_pitch: 10 }, {}]);
  expect(frames.map((f) => f.ms)).toEqual([700, 300]);
});
