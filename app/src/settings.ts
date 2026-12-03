import { SCENE_IDS, type EnergyScenario, type SceneId } from "./contracts";

/**
 * Everything here can be changed without touching code by editing
 * app/public/config/model-settings.json (or dist/config/model-settings.json
 * in a built copy) and reloading the page. Missing or invalid entries fall
 * back to these defaults, so a typo cannot stop the model from starting.
 */
export interface ModelSettings {
  readonly start: {
    readonly scene: SceneId;
    readonly year: number;
    readonly energyScenario: EnergyScenario;
  };
  readonly timeline: {
    readonly playStepYears: number;
    readonly playIntervalMs: number;
  };
  readonly terrain: { readonly displayHeightScale: number };
  readonly camera: {
    readonly home: readonly [number, number, number];
    readonly target: readonly [number, number, number];
  };
  readonly layers: Readonly<Record<LayerId, boolean>>;
  readonly snakeRiver: {
    readonly enabled: boolean;
    readonly showTributaries: boolean;
    readonly showGauges: boolean;
    readonly mainstemColor: string;
    readonly tributaryColor: string;
    readonly mainstemWidth: number;
    readonly tributaryWidth: number;
    readonly gaugeColor: string;
    readonly gaugeNoRecordColor: string;
    readonly gaugeCfsPerUnitHeight: number;
    readonly headlineGaugeSiteNo: string;
  };
  readonly sceneText: Readonly<
    Partial<
      Record<
        SceneId,
        {
          readonly eyebrow?: string;
          readonly title?: string;
          readonly copy?: string;
        }
      >
    >
  >;
}

export const LAYER_IDS = [
  "dams",
  "hydroDams",
  "energyPlants",
  "espamGrid",
  "espamHeads",
  "tvgwfmHeads",
  "aquiferBottoms",
  "measuredWells",
  "screeningBranches",
] as const;
export type LayerId = (typeof LAYER_IDS)[number];

const ENERGY_SCENARIOS: readonly EnergyScenario[] = [
  "base",
  "dc25",
  "dc50",
  "all25",
  "all50",
  "drought",
  "n1",
];

export const DEFAULT_SETTINGS: ModelSettings = {
  start: { scene: "energy", year: 2026, energyScenario: "base" },
  timeline: { playStepYears: 25, playIntervalMs: 300 },
  terrain: { displayHeightScale: 0.66 },
  camera: { home: [112, 92, 132], target: [0, -2, 0] },
  layers: {
    dams: true,
    hydroDams: true,
    energyPlants: true,
    espamGrid: true,
    espamHeads: true,
    tvgwfmHeads: true,
    aquiferBottoms: true,
    measuredWells: true,
    screeningBranches: true,
  },
  snakeRiver: {
    enabled: true,
    showTributaries: true,
    showGauges: true,
    mainstemColor: "#3fd0ff",
    tributaryColor: "#2f8fd8",
    mainstemWidth: 0.9,
    tributaryWidth: 0.45,
    gaugeColor: "#aaf3ff",
    gaugeNoRecordColor: "#6b7f8c",
    gaugeCfsPerUnitHeight: 1500,
    headlineGaugeSiteNo: "13269000",
  },
  sceneText: {},
};

type Json = Record<string, unknown>;
const isObject = (value: unknown): value is Json =>
  !!value && typeof value === "object" && !Array.isArray(value);
const number = (value: unknown, fallback: number, min: number, max: number) =>
  typeof value === "number" && Number.isFinite(value)
    ? Math.min(max, Math.max(min, value))
    : fallback;
const bool = (value: unknown, fallback: boolean) =>
  typeof value === "boolean" ? value : fallback;
const color = (value: unknown, fallback: string) =>
  typeof value === "string" && /^#[0-9a-f]{6}$/iu.test(value)
    ? value
    : fallback;
const triple = (
  value: unknown,
  fallback: readonly [number, number, number],
): readonly [number, number, number] =>
  Array.isArray(value) &&
  value.length === 3 &&
  value.every((entry) => typeof entry === "number" && Number.isFinite(entry))
    ? (value as unknown as readonly [number, number, number])
    : fallback;

/** Merge a hand-edited settings object over the defaults, ignoring bad values. */
export function mergeSettings(candidate: unknown): ModelSettings {
  const root = isObject(candidate) ? candidate : {};
  const start = isObject(root.start) ? root.start : {};
  const timeline = isObject(root.timeline) ? root.timeline : {};
  const terrain = isObject(root.terrain) ? root.terrain : {};
  const camera = isObject(root.camera) ? root.camera : {};
  const layers = isObject(root.layers) ? root.layers : {};
  const river = isObject(root.snakeRiver) ? root.snakeRiver : {};
  const text = isObject(root.sceneText) ? root.sceneText : {};
  const d = DEFAULT_SETTINGS;
  const sceneText: Record<string, Json> = {};
  for (const scene of SCENE_IDS) {
    const entry = text[scene];
    if (!isObject(entry)) continue;
    const clean: Json = {};
    for (const field of ["eyebrow", "title", "copy"] as const)
      if (typeof entry[field] === "string" && entry[field] !== "")
        clean[field] = entry[field];
    if (Object.keys(clean).length) sceneText[scene] = clean;
  }
  return {
    start: {
      scene: (SCENE_IDS as readonly unknown[]).includes(start.scene)
        ? (start.scene as SceneId)
        : d.start.scene,
      year: Math.round(number(start.year, d.start.year, -15_000, 2100)),
      energyScenario: (ENERGY_SCENARIOS as readonly unknown[]).includes(
        start.energyScenario,
      )
        ? (start.energyScenario as EnergyScenario)
        : d.start.energyScenario,
    },
    timeline: {
      playStepYears: Math.round(
        number(timeline.playStepYears, d.timeline.playStepYears, 1, 1000),
      ),
      playIntervalMs: number(
        timeline.playIntervalMs,
        d.timeline.playIntervalMs,
        50,
        10_000,
      ),
    },
    terrain: {
      displayHeightScale: number(
        terrain.displayHeightScale,
        d.terrain.displayHeightScale,
        0.1,
        3,
      ),
    },
    camera: {
      home: triple(camera.home, d.camera.home),
      target: triple(camera.target, d.camera.target),
    },
    layers: Object.fromEntries(
      LAYER_IDS.map((id) => [id, bool(layers[id], d.layers[id])]),
    ) as Record<LayerId, boolean>,
    snakeRiver: {
      enabled: bool(river.enabled, d.snakeRiver.enabled),
      showTributaries: bool(
        river.showTributaries,
        d.snakeRiver.showTributaries,
      ),
      showGauges: bool(river.showGauges, d.snakeRiver.showGauges),
      mainstemColor: color(river.mainstemColor, d.snakeRiver.mainstemColor),
      tributaryColor: color(river.tributaryColor, d.snakeRiver.tributaryColor),
      mainstemWidth: number(
        river.mainstemWidth,
        d.snakeRiver.mainstemWidth,
        0.05,
        6,
      ),
      tributaryWidth: number(
        river.tributaryWidth,
        d.snakeRiver.tributaryWidth,
        0.05,
        6,
      ),
      gaugeColor: color(river.gaugeColor, d.snakeRiver.gaugeColor),
      gaugeNoRecordColor: color(
        river.gaugeNoRecordColor,
        d.snakeRiver.gaugeNoRecordColor,
      ),
      gaugeCfsPerUnitHeight: number(
        river.gaugeCfsPerUnitHeight,
        d.snakeRiver.gaugeCfsPerUnitHeight,
        10,
        1_000_000,
      ),
      headlineGaugeSiteNo:
        typeof river.headlineGaugeSiteNo === "string"
          ? river.headlineGaugeSiteNo
          : d.snakeRiver.headlineGaugeSiteNo,
    },
    sceneText: sceneText as ModelSettings["sceneText"],
  };
}

export const SETTINGS_PATH = "config/model-settings.json";

export interface SettingsLoad {
  readonly settings: ModelSettings;
  /** Null when the file loaded; otherwise why defaults are in use. */
  readonly error: string | null;
}

export async function loadModelSettings(): Promise<SettingsLoad> {
  try {
    const response = await fetch(new URL(SETTINGS_PATH, document.baseURI), {
      cache: "no-store",
    });
    if (!response.ok)
      throw new Error(`settings request failed with ${response.status}`);
    return { settings: mergeSettings(await response.json()), error: null };
  } catch (error) {
    return {
      settings: DEFAULT_SETTINGS,
      error: error instanceof Error ? error.message : "unknown settings error",
    };
  }
}
