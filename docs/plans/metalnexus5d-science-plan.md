# MetalNexus5D: from illustrative indices to a model Boise scientists can use

Sources: `~/.local/bin/uofi-nexus-5d.rs` (solver, 74 KB),
`uofi-mbp-metal-nexus5d.swift` (renderer, 68 KB), `uofi-mbp-metal-espa.swift`,
`uofi-espa-tv.rs`, `~/work/espa_treasure_valley/{data,dist}`.
Line numbers refer to those files as of 2026-11-26.

## 1. What it does today (verified)

**Two different things share the name "model".**

1. A **station water balance** (`step_station_water_balance`, `rs:495-588`):
   degree-day snow with lapse rate, AR(1) Boise River response with a Lucky Peak
   (1955) damping term, a scalar groundwater bucket with a 1995 pumping ramp, a
   lagged springs term, linear Snake River and reservoir storage, and an HDD/CDD
   load model. It is **calibrated by grid search against real data**
   (USGS NWIS gauges and wells, NRCS SNOTEL, Daymet, USBR Hydromet, EIA) on
   1895–2015 and scored with KGE. This part is legitimate and worth keeping.
2. A **64×32×5 field of dimensionless indices** (`rs:985-1115`): a 5-point
   Laplacian with hand-placed Gaussian sources for pumping, MAR, urban centres and
   a springs box at fixed fractional coordinates, nudged toward targets during the
   observed period and clamped to [0.05, 1.25]. It has no transmissivity,
   storativity, cell size, units or mass balance. Cells are ~7.75 × 7.6 km. This is
   what the cube displays, and it is not a groundwater model.

**"5D" = x, y, theme, month, scenario.** The Z axis holds five *themes* (basalt
head, shallow/canals, urban, grid, atmosphere), not depth. Only Z0 and Z1 carry
state month to month (`rs:1396-1400`). Time is 2,184 months (1895–2076) stored
every 4th month; 12 "worldlines" are scalar-multiplier scenarios (`rs:326-341`).

**Forecasts are replays.** 2027–2076 reuses 1895–1945 forcing (`m % len_h`,
`rs:526, 870`); drought/flood worldlines loop 2001–04 and 1997. There is **no
Monte Carlo and no random number generator** in the solver. The p05/p95 "bands"
(`rs:756-791`) are relative-error constants, 4 of 7 pinned at their clamp limits,
and the renderer never reads them. The older `uofi-espa-tv` Monte Carlo reports
20,000 runs but returns identical springs flow with and without MAR
(854.5 → 854.5 cfs) and zero shortage probability, i.e. it is insensitive.

**Skill is weak where it matters** (`dist/nexus_5d_summary.json`):

| Station | Train KGE | Holdout KGE (2016–2026) |
|---|---|---|
| ESPA groundwater head | 0.61 | **0.03** |
| Boise River | 0.68 | 0.27 |
| Box Canyon springs | 0.75 | 0.22 |
| Snake River at King Hill | 0.32 | 0.36 |
| USBR 7-reservoir storage | 0.38 | 0.39 |
| SNOTEL SWE | 0.88 | 0.91 |
| Idaho grid load | 0.00 (no data before 2019) | 0.64 |

The groundwater "head" observation is `1045 − mean depth of all HUC 1704/1705
wells × 0.3048` (`rs:606, 771`). The well mix changes over time (196 ft in 1895,
361 ft in 2026), so the series drifts for reasons unrelated to the aquifer.

**The renderer hides the model.** `showVoxels` defaults to `false`
(`swift:540`), so the default view is terrain, buildings and water that are
**not driven by the solver**. Reservoir fill and snowline come from the worldline
index and a seasonal sine (`swift:1149-1150`), not data. The HUD labels the
tensor as "m NAVD88", "MW", "in SWE" (`swift:527, 1407`) although it holds u8
indices in 0–1.25. The worldline slider interpolates between unrelated scenarios
(`swift:147-157`). `waitUntilCompleted` runs every frame (`swift:1064`) and the
render thread re-reads a 67 MB tensor every 1.5 s (`swift:1035-1043`).

**Ignored inputs that would fix much of this** already sit in
`dist/layers/`: IDWR ESPAM 2.2 response functions and river cells, the ESPA
model outline, SNOTEL basin stations, HIFLD transmission, COMPASS TAZ demographics
and urban plats, Boise zoning and permits. The solver reads none of them.

## 2. Target

A cube whose spatial layers are **real model state in SI units on a projected
grid** (heads in metres NAVD88, flows in m³/s, storage in m³, SWE in mm), whose
future is driven by **named climate and management scenarios**, whose
**uncertainty comes from an ensemble**, and whose every number can be traced to
IDWR, USGS, USBR, NRCS or EIA. The Metal renderer then becomes a legitimate
communication tool for the Treasure Valley and ESPA communities.

## 3. Plan

### Phase 0 — Truth in labeling (2–4 days, this Mac)

| # | Change | Where |
|---|---|---|
| 0.1 | Label the cube as **indices (0–1.25, dimensionless)** in the HUD and legend until real units exist. | `swift:527, 1407` |
| 0.2 | Show model output by default (`showVoxels = true`) or show an explicit "model layer off" banner. | `swift:540, 1211` |
| 0.3 | Snap the worldline slider to integers; remove cross-scenario interpolation or label it "blend (non-physical)". | `swift:147-157, 1392` |
| 0.4 | Drive reservoir fill and snowline from the solver series (`rs` storage, SNOTEL SWE), not `seasonWave`. | `swift:1149-1150` |
| 0.5 | Fix Mercator-on-lat/lon texture mapping; reproject `basin_ortho_2048.jpg` to the grid's CRS, add mipmaps. | `swift:937-939` |
| 0.6 | Make compute asynchronous (no `waitUntilCompleted`), hot-reload on a background queue with triple buffering. | `swift:1035-1064` |
| 0.7 | Show train/holdout KGE and the OBS/SIM boundary in the UI; show p05/p95 bands once they are real. | HUD |
| 0.8 | Put the grid's extent, cell size and EPSG in `nexus_5d_summary.json` and the tensor header. | `rs:1382-1508` |

### Phase 1 — Replace the index field with real groundwater physics (4–8 weeks)

Two defensible routes; the first is faster, the second is what IDWR and USGS use.

**Route A — proper 2D groundwater flow in SI units (weeks).**
Solve the confined/unconfined flow equation
`S ∂h/∂t = ∇·(T ∇h) + R − Q_pump − Q_springs` on a projected grid (EPSG:8826
Idaho TM or UTM 11N, 1–2 km cells) with transmissivity and storativity taken from
**ESPAM 2.2** (IDWR, public) and recharge from the calibrated station balance.
Implicit time step (monthly), conjugate-gradient solve in Rust (`nalgebra-sparse`)
or Python (`scipy.sparse`). Check mass balance every step and print it. Springs
as head-dependent drains with ESPAM river-cell conductances
(`idwr_espam22_river_cells.geojson`). This alone turns Z0 into metres.

**Route B — run the official models (months, HSC).**
- ESPA: **ESPAM 2.2** is a MODFLOW model published by IDWR; run **MODFLOW 6**
  (USGS, public domain) through **FloPy** on `hsc`, read heads as NetCDF.
- Treasure Valley: IDWR's **Treasure Valley groundwater flow model** (TVHP /
  2020s MODFLOW release) gives the Boise-area aquifer system with real layers
  (shallow alluvial through deeper sedimentary units) in place of a Gaussian at
  (0.15, 0.39). Request the model files from IDWR; they are public records.
- Import heads and budgets as the Z0/Z1 strata; keep the station balance for
  surface water and load.

**Either route:** replace the thematic Z axis with **real depth layers** for the
aquifer strata and move urban/grid/atmosphere into separate 2D overlays, so the
vertical axis means what it looks like.

### Phase 2 — Honest uncertainty (2–3 weeks)

- **Ensemble:** Latin-hypercube perturbation of the calibrated parameters and of
  recharge/pumping inputs (≥ 200 members, trivial on `hsc`); or wire the existing
  **INL RAVEN** deck (`uofi-litho-atmo`) to drive it. Store p05/p50/p95 per cell
  per month and render spread as transparency/hatching.
- **Groundwater observation:** replace the mean-depth composite with per-well
  **standardized anomalies** (or IDWR's index wells), compared cell-by-cell to
  model heads. Expect the 0.03 KGE to become a real number, good or bad.
- **Proper validation:** hold out 2016–2026 for every series; give grid load its
  own window (EIA begins 2019). Add spatial validation against ESPAM 2.2 heads.
- **Monte Carlo sanity test:** MAR on vs off must change springs flow; add a unit
  test that fails if `uofi-espa-tv` returns identical results.

### Phase 3 — Real futures instead of replays (3–4 weeks)

- **Climate:** downscaled **LOCA2/CMIP6** precipitation and temperature for the
  Boise and upper Snake basins (SSP2-4.5, SSP5-8.5), plus NWS CPC seasonal
  outlooks for the near term. Feed them to the calibrated snow and runoff model.
- **Management:** IDWR curtailment/mitigation scenarios, the ESPA Settlement
  recharge target (~250 kAF/yr), USBR Boise River operations, Idaho Power load
  forecasts, COMPASS population projections (`compass_taz_demographics.json`).
- Name worldlines by their drivers ("SSP2-4.5 + settlement recharge"), not
  "ω6 Sprawl".

### Phase 4 — Visual fidelity (in parallel; shares the MetalSplat4D plan)

- Terrain from 3DEP 1 m lidar and NAIP (public domain) instead of a 2 km DSM
  and a 240 m/pixel ortho; vertical exaggeration as a labeled control, default 1×.
- Sun/sky from real date and location, aerial perspective, cascaded shadows,
  HDR + tone mapping, MSAA, sRGB.
- Water surfaces at modelled stage and reservoir elevation; snow extent from
  SNOTEL/SNODAS, not `sin(t)`.
- Use the unused 4 m corridor orthos and DSMs for the four sites.

### Phase 5 — Interoperability and delivery

- Export **NetCDF-CF** (and Zarr) with `crs`, `x/y` in metres, `time` as dates,
  units attributes; GeoTIFF per layer/month; keep the raw `.u8` only as a cache.
- Publish a web viewer (the existing `index.html`) that reads the NetCDF via
  Zarr, so IDWR / USGS Idaho WSC / Boise State / COMPASS / City of Boise staff
  can look without installing anything.
- Provenance manifest: data sources with retrieval dates, model versions,
  calibration metrics, ensemble size, SHA-256 of outputs, matching the endpoint's
  release workflow.

## 4. Acceptance criteria

| Item | Measure |
|---|---|
| Units | Every spatial layer has SI units and a CRS; a `cf-checker` pass on the NetCDF |
| Physics | Mass balance error < 0.5 % per step; heads within ESPAM 2.2 ±5 m where comparable |
| Skill | Holdout KGE ≥ 0.5 for Boise River, Box Canyon and reservoir storage; GW anomalies KGE ≥ 0.4 |
| Uncertainty | ≥ 200-member ensemble; bands not at clamp limits; MAR sensitivity test passes |
| Futures | At least two CMIP6 scenarios and two management scenarios, named by driver |
| UI honesty | Default view shows model output; no "m NAVD88" on an index; no scenario blending |
| Performance | No per-frame GPU wait; 60 fps on M1 Pro with the full cube; loads off the render thread |
| Delivery | NetCDF + web viewer + provenance manifest for each release |

## 5. Suggested order of work

1. Phase 0 now; it costs days and removes the misleading parts.
2. Phase 1 Route A (SI groundwater flow with ESPAM 2.2 parameters) as the
   bridge; start the IDWR data request for Route B in parallel.
3. Phase 2 ensemble and the per-well observation fix.
4. Phase 3 scenarios, then Phase 4/5 as the visuals from the splat plan mature.

## 6. Status (2026-11-26)

| Item | Status |
|---|---|
| 0.1 index labeling | done |
| 0.2 model output visible by default | done |
| 0.3 integer worldline slider | done (Antigravity) |
| 0.4 data-driven reservoir fill / snowline | done (Antigravity, `series_keyframes`) |
| 0.5 Mercator-correct ortho UVs + mipmaps | done |
| 0.6 async compute, background hot reload | done; `waitUntilCompleted` remains only in `--headless-bench` |
| 0.7 KGE and bands in UI | open |
| 0.8 CRS in summary/tensor | `crs` recorded in `nexus_5d_summary.json` (Antigravity); tensor header still raw |

Next: Phase 1 Route A (projected EPSG:8826 groundwater flow with ESPAM 2.2 parameters) is in progress in the Antigravity lane.

### Later on 2026-11-26
- 0.7 KGE in UI: done in MetalSplat4D's validation drawer (shared data); the drawer recomputes KGE from flagged observed months and matches `nexus_5d_summary.json` for all 7 stations.
- 4 visual fidelity: solar sun (month + hour), sun-intensity-scaled lighting and aerial perspective added to the Nexus terrain; sky-following background.
- Data note: `historic_1895_2026_monthly.json` field `eia_demand_mwh` holds daily MWh (the solver divides by 24); rename or document it.

### Round 3 note (2026-11-26, late)
- GPU groundwater PDE and in-app ensemble were proposed for the renderer and **declined**: the SI groundwater solver belongs in the Rust lane (Phase 1 Route A); the renderer will display exported heads (potentiometric mesh, Darcy vectors) and ensemble P05–P50–P95 rather than host a second model.

### Polish sprint note (2026-11-26, night)
- Camera pitch sign fixed (was rendering from below the terrain); `--capture-beauty` added (`nexus5d_strata_cutaway.png`).
- Nexus HDR/sky/bloom and Smoked Crystal chrome remain open; the 4 m corridor orthos are only in MetalSplat4D so far.
