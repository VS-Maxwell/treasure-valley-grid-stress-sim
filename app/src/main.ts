import "./styles.css";

import { RuntimeDiagnostics } from "./diagnostics/RuntimeDiagnostics";
import { loadEiaHydropower } from "./data/loadEiaHydropower";
import { loadEiaRegionalEnergy } from "./data/loadEiaRegionalEnergy";
import { loadEnergyScreening } from "./data/loadEnergyScreening";
import { loadEspamGrid } from "./data/loadEspamGrid";
import { loadEspamHeads } from "./data/loadEspamHeads";
import { loadGridCore } from "./data/loadGridCore";
import { loadMeasuredGroundwater } from "./data/loadMeasuredGroundwater";
import { loadMeasuredGroundwaterSites } from "./data/loadMeasuredGroundwaterSites";
import { loadOfflinePack } from "./data/loadOfflinePack";
import { loadRegionalTerrain } from "./data/loadRegionalTerrain";
import { loadRegionalDams } from "./data/loadRegionalDams";
import { loadSnakeRiver } from "./data/loadSnakeRiver";
import { loadTvgwfmBottoms } from "./data/loadTvgwfmBottoms";
import { loadTvgwfmGrid } from "./data/loadTvgwfmGrid";
import { loadTvgwfmHeads } from "./data/loadTvgwfmHeads";
import { loadTvgwfmTimeseries } from "./data/loadTvgwfmTimeseries";
import { loadStatewideMaster } from "./data/loadStatewideMaster";
import { InputController } from "./input/InputController";
import { CanvasFallbackRenderer } from "./render/CanvasFallbackRenderer";
import type {
  RendererAdapter,
  RendererMetrics,
} from "./render/RendererAdapter";
import { SimulationStore } from "./simulation/SimulationStore";
import { applySceneTextOverrides } from "./simulation/sceneContent";
import { INITIAL_STATE, truthStateForView } from "./contracts";
import { loadModelSettings } from "./settings";
import { probeEsriGateway } from "./services/esriGateway";
import { HudController } from "./ui/HudController";

declare global {
  interface Window {
    TV_SIM_DIAGNOSTICS: () => ReturnType<RuntimeDiagnostics["snapshot"]>;
  }
}

function required<T extends HTMLElement>(selector: string): T {
  const element = document.querySelector<T>(selector);
  if (!element) throw new Error(`Required element is missing: ${selector}`);
  return element;
}

async function boot(): Promise<void> {
  const diagnostics = new RuntimeDiagnostics();
  const esriProbe = probeEsriGateway();
  window.TV_SIM_DIAGNOSTICS = () => diagnostics.snapshot();
  const [
    grid,
    tvgwfm,
    tvgwfmHeads,
    tvgwfmTimeseries,
    measuredGroundwater,
    measuredGroundwaterSites,
    offlinePack,
    terrainLoad,
    damLoad,
    bottomLoad,
    espamLoad,
    espamHeadLoad,
    hydropowerLoad,
    regionalEnergyLoad,
    energyScreening,
    statewideLoad,
    settingsLoad,
    snakeRiverLoad,
  ] = await Promise.all([
    loadGridCore(),
    loadTvgwfmGrid(),
    loadTvgwfmHeads(),
    loadTvgwfmTimeseries(),
    loadMeasuredGroundwater(),
    loadMeasuredGroundwaterSites(),
    loadOfflinePack(),
    loadRegionalTerrain()
      .then((terrain) => ({ terrain, error: null }))
      .catch((error: unknown) => ({
        terrain: null,
        error:
          error instanceof Error ? error.message : "Unknown terrain load error",
      })),
    loadRegionalDams()
      .then((dams) => ({ dams, error: null }))
      .catch((error: unknown) => ({
        dams: null,
        error:
          error instanceof Error ? error.message : "Unknown dam load error",
      })),
    loadTvgwfmBottoms()
      .then((bottoms) => ({ bottoms, error: null }))
      .catch((error: unknown) => ({
        bottoms: null,
        error:
          error instanceof Error
            ? error.message
            : "Unknown aquifer-bottom load error",
      })),
    loadEspamGrid()
      .then((espam) => ({ espam, error: null }))
      .catch((error: unknown) => ({
        espam: null,
        error:
          error instanceof Error
            ? error.message
            : "Unknown ESPAM grid load error",
      })),
    loadEspamHeads()
      .then((heads) => ({ heads, error: null }))
      .catch((error: unknown) => ({
        heads: null,
        error:
          error instanceof Error
            ? error.message
            : "Unknown ESPAM head load error",
      })),
    loadEiaHydropower()
      .then((hydropower) => ({ hydropower, error: null }))
      .catch((error: unknown) => ({
        hydropower: null,
        error:
          error instanceof Error
            ? error.message
            : "Unknown EIA hydropower load error",
      })),
    loadEiaRegionalEnergy()
      .then((regionalEnergy) => ({ regionalEnergy, error: null }))
      .catch((error: unknown) => ({
        regionalEnergy: null,
        error:
          error instanceof Error
            ? error.message
            : "Unknown EIA regional energy load error",
      })),
    loadEnergyScreening(),
    loadStatewideMaster()
      .then((statewide) => ({ statewide, error: null }))
      .catch((error: unknown) => ({
        statewide: null,
        error:
          error instanceof Error
            ? error.message
            : "Unknown statewide master load error",
      })),
    loadModelSettings(),
    loadSnakeRiver()
      .then((network) => ({ network, error: null }))
      .catch((error: unknown) => ({
        network: null,
        error:
          error instanceof Error
            ? error.message
            : "Unknown Snake River load error",
      })),
  ]);
  const settings = settingsLoad.settings;
  if (settingsLoad.error)
    console.warn(
      "config/model-settings.json unavailable; using built-in defaults:",
      settingsLoad.error,
    );
  if (snakeRiverLoad.error)
    console.error("USGS Snake River pack unavailable", snakeRiverLoad.error);
  applySceneTextOverrides(settings.sceneText);
  if (terrainLoad.error)
    console.error("USGS regional terrain unavailable", terrainLoad.error);
  if (damLoad.error)
    console.error("USACE regional dam inventory unavailable", damLoad.error);
  if (bottomLoad.error)
    console.error("TVGWFM aquifer bottoms unavailable", bottomLoad.error);
  if (espamLoad.error)
    console.error("IDWR ESPAM grid unavailable", espamLoad.error);
  if (espamHeadLoad.error)
    console.error("IDWR ESPAM archived heads unavailable", espamHeadLoad.error);
  if (hydropowerLoad.error)
    console.error("EIA hydropower inventory unavailable", hydropowerLoad.error);
  if (regionalEnergyLoad.error)
    console.error(
      "EIA regional energy inventory unavailable",
      regionalEnergyLoad.error,
    );
  diagnostics.setDataReceipt(
    grid.source_sha256,
    grid.trans.features.length,
    grid.subs.features.length,
  );

  const store = new SimulationStore({
    ...INITIAL_STATE,
    scene: settings.start.scene,
    year: settings.start.year,
    energyScenario: settings.start.energyScenario,
    truthState: truthStateForView(settings.start.scene, settings.start.year),
  });
  let renderer: RendererAdapter | null = null;
  let timelineTimer: number | null = null;

  const syncTimeline = (playing: boolean): void => {
    if (timelineTimer !== null) window.clearInterval(timelineTimer);
    timelineTimer = playing
      ? window.setInterval(
          () => store.tick(settings.timeline.playStepYears),
          settings.timeline.playIntervalMs,
        )
      : null;
  };

  const actions = {
    explore: (): void => {
      store.explore();
      renderer?.focusHome();
    },
    follow: (): void => store.follow(),
    compare: (): void => store.toggleCompare(),
    stress: (): void => store.stress(),
    inspect: (): void => store.openDrawer("evidence"),
    ask: (): void => store.openDrawer("ask"),
    statewide: (): void => store.openDrawer("statewide"),
  };

  const hud = new HudController(
    store,
    grid,
    tvgwfmHeads,
    tvgwfmTimeseries,
    measuredGroundwater,
    offlinePack,
    terrainLoad.terrain,
    terrainLoad.error,
    damLoad.dams,
    damLoad.error,
    hydropowerLoad.hydropower,
    hydropowerLoad.error,
    regionalEnergyLoad.regionalEnergy,
    regionalEnergyLoad.error,
    bottomLoad.bottoms,
    bottomLoad.error,
    espamLoad.espam,
    espamLoad.error,
    espamHeadLoad.heads,
    espamHeadLoad.error,
    energyScreening,
    actions,
    statewideLoad.statewide,
    statewideLoad.error,
  );
  hud.setSnakeRiver(
    settings.snakeRiver.enabled ? snakeRiverLoad.network : null,
    snakeRiverLoad.error,
    settings.snakeRiver.headlineGaugeSiteNo,
  );
  hud.connect();

  const recordMetrics = (metrics: RendererMetrics): void => {
    diagnostics.recordMetrics(metrics);
    hud.setMetrics(metrics);
  };

  const activateFallback = (reason: string, contextLost = false): void => {
    renderer?.dispose();
    if (contextLost) diagnostics.recordContextLoss();
    const fallback = new CanvasFallbackRenderer(
      required("#fallback-canvas"),
      grid,
      energyScreening,
      {
        onContextLost: () => undefined,
        onMetrics: recordMetrics,
      },
    );
    renderer = fallback;
    diagnostics.setRenderer(fallback.kind);
    fallback.mount();
    fallback.applyState(store.state);
    fallback.start();
    hud.setLoadingDetail(reason);
    hud.setReady(fallback.kind);
  };

  const input = new InputController({
    selectScene: (scene) => store.selectScene(scene),
    ...actions,
    playTime: () => store.togglePlaying(),
    close: () => store.closeDrawer(),
  });
  input.connect();

  store.subscribe((state, previous) => {
    hud.render(state);
    renderer?.applyState(state);
    if (state.playing !== previous.playing) syncTimeline(state.playing);
  });

  const forceCanvas =
    new URLSearchParams(window.location.search).get("renderer") === "canvas";
  if (forceCanvas) {
    activateFallback(
      "Canvas mode was selected explicitly for degraded operation testing.",
    );
  } else
    try {
      hud.setLoadingDetail(
        "Creating the Three.js terrain and merged grid layers…",
      );
      const { ThreeCockpitRenderer } =
        await import("./render/ThreeCockpitRenderer");
      const three = new ThreeCockpitRenderer(
        required("#playfield"),
        grid,
        tvgwfm,
        tvgwfmHeads,
        measuredGroundwaterSites,
        terrainLoad.terrain,
        damLoad.dams,
        hydropowerLoad.hydropower,
        regionalEnergyLoad.regionalEnergy,
        bottomLoad.bottoms,
        espamLoad.espam,
        espamHeadLoad.heads,
        energyScreening,
        {
          onContextLost: () =>
            activateFallback(
              "WebGL context was lost; switched to the bounded Canvas view.",
              true,
            ),
          onMetrics: recordMetrics,
        },
      );
      renderer = three;
      diagnostics.setRenderer(three.kind);
      three.applySettings(settings);
      three.setSnakeRiver(snakeRiverLoad.network);
      three.mount();
      three.applyState(store.state);
      three.start();
      const splatUrl = new URLSearchParams(window.location.search).get("splat");
      hud.setGaussianSplatStatus(splatUrl ? "loading" : "not-configured");
      if (splatUrl) {
        const loaded = await three.loadGaussianSplat(splatUrl);
        hud.setGaussianSplatStatus(loaded ? "ready" : "failed");
      }
      hud.setReady(three.kind);
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : "Unknown WebGL startup failure";
      activateFallback(
        `3D renderer unavailable (${message}); using the bounded Canvas view.`,
      );
    }

  const esriGateway = await esriProbe;
  let esriImageryActive = false;
  if (esriGateway.connected && esriGateway.imageryUrl)
    esriImageryActive =
      (await renderer?.loadImageryOverlay?.(esriGateway.imageryUrl)) ?? false;
  hud.setEsriGateway(esriGateway, esriImageryActive);

  window.addEventListener("beforeunload", () => {
    if (timelineTimer !== null) window.clearInterval(timelineTimer);
    input.disconnect();
    renderer?.dispose();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      renderer?.stop();
      syncTimeline(false);
    } else {
      renderer?.start();
      syncTimeline(store.state.playing);
    }
  });
}

void boot().catch((error: unknown) => {
  const message =
    error instanceof Error ? error.message : "Unknown startup error";
  const fatal = document.querySelector<HTMLElement>("#fatal");
  const loading = document.querySelector<HTMLElement>("#loading");
  if (fatal) {
    fatal.hidden = false;
    fatal.textContent = `Simulator startup failed: ${message}`;
  }
  loading?.classList.add("ready");
  console.error("Treasure Valley simulator startup failed", error);
});
