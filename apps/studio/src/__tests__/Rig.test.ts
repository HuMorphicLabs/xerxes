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
