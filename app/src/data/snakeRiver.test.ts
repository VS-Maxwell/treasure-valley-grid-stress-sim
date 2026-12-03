import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import {
  gaugeFlow,
  snakeRiverVertexCount,
  validateSnakeRiver,
} from "./snakeRiver";

const shipped = validateSnakeRiver(
  JSON.parse(
    readFileSync(
      new URL(
        "../../public/data/usgs-snake-river-network-v1.json",
        import.meta.url,
      ),
      "utf8",
    ),
  ),
);

describe("Snake River pack", () => {
  it("ships the mainstem and tributaries inside the scene bounds", () => {
    expect(shipped.truth_state).toBe("observed");
    expect(shipped.rivers.map((river) => river.id)).toContain("snake");
    expect(snakeRiverVertexCount(shipped)).toBeGreaterThan(1000);
    for (const river of shipped.rivers)
      for (const line of river.lines)
        for (const [longitude, latitude] of line) {
          expect(longitude).toBeGreaterThanOrEqual(-119);
          expect(longitude).toBeLessThanOrEqual(-111);
          expect(latitude).toBeGreaterThanOrEqual(42);
          expect(latitude).toBeLessThanOrEqual(46);
        }
  });

  it("carries a long USGS record at Weiser", () => {
    const weiser = shipped.gauges.find((g) => g.site_no === "13269000");
    expect(weiser).toBeDefined();
    expect(Object.keys(weiser!.annual_mean_cfs).length).toBeGreaterThan(100);
    expect(weiser!.period_mean_cfs).toBeGreaterThan(10_000);
    expect(weiser!.period_mean_cfs).toBeLessThan(30_000);
  });

  it("uses the year's record when present and the period mean otherwise", () => {
    const gauge = {
      ...shipped.gauges[0]!,
      period_mean_cfs: 100,
      annual_mean_cfs: { "1997": 250 },
    };
    expect(gaugeFlow(gauge, 1997)).toEqual({ cfs: 250, forYear: true });
    expect(gaugeFlow(gauge, 2050)).toEqual({ cfs: 100, forYear: false });
  });

  it("rejects a hand edit that breaks the shape", () => {
    expect(() =>
      validateSnakeRiver({ ...shipped, rivers: [{ name: "x", lines: [] }] }),
    ).toThrow(/river 1/u);
    expect(() => validateSnakeRiver({ ...shipped, truth_state: "x" })).toThrow(
      /truth_state/u,
    );
  });
});
