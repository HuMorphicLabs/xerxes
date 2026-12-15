export type Sample = { label: string; pixels: Uint8ClampedArray };
// Distance between downsampled camera frames, ignoring the alpha channel.
export function distance(a: Uint8ClampedArray, b: Uint8ClampedArray) {
  let sum = 0;
  for (let i = 0; i < a.length; i++)
    if (i % 4 !== 3) sum += Math.abs(a[i]! - b[i]!);
  return sum / (a.length * 0.75 * 255);
}
export function classify(frame: Uint8ClampedArray, samples: Sample[]) {
  const nearest = samples
    .map(({ pixels, label }) => ({ label, d: distance(frame, pixels) }))
    .sort((a, b) => a.d - b.d)
    .slice(0, 3);
  const winner = nearest.find(
    (n) => nearest.filter((m) => m.label === n.label).length >= 2,
  );
  return winner?.label ?? "Uncertain";
}
