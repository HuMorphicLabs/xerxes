import { expect, it } from "vitest";
import { classify, distance } from "@/pages/scene";
it("compares colors, ignores alpha and takes the nearest majority", () => {
  const black = Uint8ClampedArray.of(0, 0, 0, 255),
    white = Uint8ClampedArray.of(255, 255, 255, 0);
  expect(distance(black, white)).toBe(1);
  expect(
    classify(
      white,
      [black, black, white, white, white].map((pixels) => ({
        label: pixels === black ? "dark" : "light",
        pixels,
      })),
    ),
  ).toBe("light");
});
