import { describe, expect, it } from "vitest";

import { atOrAbove, cellColors, diffColor } from "./ClimateCharts";

function lum(c: string): number {
  const ch = [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16) / 255);
  const [r, g, b] = ch.map((s) => (s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}
const ratio = (a: string, b: string) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x! + 0.05) / (y! + 0.05);
};

describe("calendar colours (v3 Phase 13)", () => {
  it("follows the design scale: blue below normal, neutral at it, orange above, capped at ±12", () => {
    expect(diffColor(-12)).toBe("#1D4E89");
    expect(diffColor(0)).toBe("#EEF1EE");
    expect(diffColor(12)).toBe("#B2450D");
    expect(diffColor(-40)).toBe(diffColor(-12));
    expect(diffColor(40)).toBe(diffColor(12));
  });

  it("day numbers are readable on every cell (WCAG AA, 4.5:1), the ends unchanged", () => {
    expect(cellColors(0)).toEqual({ bg: "#EEF1EE", fg: "#101A1C" });
    expect(cellColors(-12)).toEqual({ bg: "#1D4E89", fg: "#FFFFFF" });
    for (let d = -15; d <= 15; d++) {
      const { bg, fg } = cellColors(d);
      expect(ratio(bg, fg), `diff ${d}: ${bg} on ${fg}`).toBeGreaterThanOrEqual(4.5);
    }
  });
});

describe("how often: threshold count (v3 Phase 13)", () => {
  const bins: [number, number][] = [
    [60, 5],
    [62, 3],
    [64, 9],
    [66, 0],
    [68, 1],
  ];
  it("counts the days in ranges at or above the threshold", () => {
    expect(atOrAbove(bins, 64)).toBe(10);
    expect(atOrAbove(bins, 60)).toBe(18);
    expect(atOrAbove(bins, 70)).toBe(0);
  });
});
