import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import { DEFAULT_SETTINGS, mergeSettings } from "./settings";

describe("model settings", () => {
  it("returns the defaults for an empty or broken file", () => {
    expect(mergeSettings({})).toEqual(DEFAULT_SETTINGS);
    expect(mergeSettings("not json")).toEqual(DEFAULT_SETTINGS);
  });

  it("accepts valid edits and ignores invalid ones", () => {
    const merged = mergeSettings({
      start: { scene: "water", year: 1997, energyScenario: "nope" },
      layers: { dams: false, espamGrid: "yes" },
      snakeRiver: { mainstemColor: "#ff0000", tributaryColor: "red" },
      terrain: { displayHeightScale: 99 },
      sceneText: { water: { title: "My title", copy: 7 }, bogus: {} },
    });
    expect(merged.start).toEqual({
      scene: "water",
      year: 1997,
      energyScenario: "base",
    });
    expect(merged.layers.dams).toBe(false);
    expect(merged.layers.espamGrid).toBe(true);
    expect(merged.snakeRiver.mainstemColor).toBe("#ff0000");
    expect(merged.snakeRiver.tributaryColor).toBe(
      DEFAULT_SETTINGS.snakeRiver.tributaryColor,
    );
    expect(merged.terrain.displayHeightScale).toBe(3);
    expect(merged.sceneText).toEqual({ water: { title: "My title" } });
  });

  it("keeps the shipped settings file loadable", () => {
    const shipped: unknown = JSON.parse(
      readFileSync(
        new URL("../public/config/model-settings.json", import.meta.url),
        "utf8",
      ),
    );
    const merged = mergeSettings(shipped);
    expect(merged.snakeRiver.enabled).toBe(true);
    expect(merged.start.scene).toBe("water");
  });
});
