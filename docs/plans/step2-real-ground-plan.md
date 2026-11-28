# Step 2 — Real ground near the camera (1 m DEM + 0.6 m NAIP + LOD) — plan

Date: 2026-11-27. Follows `photoreal-city-plan.md` Step 2 and absorbs the open Step 1 IV&V findings
(`~/work/receipts/step1-ivv-v2.md`). Data facts below were checked live today.

## Why this step next
Step 1 put shadows and imagery on the scene, but two things still give it away:
- **The ground is smooth.** The 4 m corridor DEM and the 2 km basin DEM have no curbs, canal banks, river terraces or freeway cuts,
  and streets float or sink where the coarse ground is wrong.
- **The imagery is soft.** One 4000-px export per corridor is about 3 m per pixel. NAIP's native resolution is 0.6 m.
It is also where the frame-time problem from Step 1 actually gets solved. Frustum culling alone still draws 93 % of building
vertices, so buildings need distance-based detail, which comes with the tile system built here.

## Data (checked 2026-11-27, all keyless)
| Source | Corridors | What came back |
|---|---|---|
| USGS 3DEP 1 m DEM (TNM API) | Boise 7 tiles / 1.15 GB · Kuna–Micron 15 / 2.47 GB · Lucky Peak 13 / 1.73 GB · Thousand Springs 9 / 2.32 GB | 10 km UTM tiles, 2020–2026 projects (overlapping projects: keep newest) |
| USGS NAIP ImageServer | all 4 | **2021 Idaho acquisition, 0.6 m, RGB + NIR** (not 0.3 m as the first plan said) |
| Existing | 4 m corridor DEM + orthos, 2 km basin DEM | stay as the far LOD levels |

Corrections to Step 1 that come from this:
- The NAIP year gate is hard-coded to "≥ 2022". It should read the acquisition year (2021), which the fetcher will write into the sidecar.
- Storage: about 7.7 GB raw download, 265 GB free on disk.

Tooling: `rasterio 1.5.2` (bundled libgdal) in `~/venvs/sci`, `gdalwarp`/`gdalbuildvrt` in `~/mamba/envs/tools/bin`.

## Constraints carried in
- **Raw data stays out of `dist/`.** `uofi-tv-verify` fails on `.tif`/`.laz` there, so raw downloads go to
  `~/work/espa_treasure_valley/cache/{3dep_1m,naip_06m}/` and runtime tiles to `~/work/espa_treasure_valley/tiles/` with an
  OCAP-scrubbed manifest. (Antigravity review, adjustment 2.)
- **Memory.** 16 GiB unified RAM shared with Xcode and Safari. Cap renderer tile memory at about 1.0 GB GPU plus 0.5 GB staging.
- **Both apps.** Land the tile code so MetalNexus5D can use it too (shared via `Nexus5DKit`), but MetalSplat4D first.
- **Deploy collisions.** The renderer source was replaced at 18:14 on 2026-11-27 by something outside this lane. The review
  describes a "Teamwork M5 live deploy to uofi-mbp", which is the likely candidate. Before installing anything, check the live
  file's mtime and content against the expected base (as done for Step 1), and keep every change as a re-appliable patch.

## Status (2026-11-27, evening)
- **Done:** Day 0 fixes and 2c building cells, installed. Downtown 10.0 ms (was 15.5), BSU 9.1 ms (was 17.9), basin 12.0 ms (was 19.7).
  Street views draw 17–27 % of building vertices (was 93 %).
- **Done:** 2a tiler for Boise (`tools/ground-tiles`): 1463 tiles, RMSE 0.011 m, seams exact.
- **Both independently reviewed:** IV&V PASS-WITH-FINDINGS. Receipt `~/work/receipts/step2-day0-cells-tiler-2026-11-27.md`.
- **New major finding:** the existing Boise corridor and basin DSMs read about 130–150 m high, with 70–85 m scatter (checked
  against USGS EPQS). They set the ground under buildings, roads and pump sites today. 2b therefore has to move *all* ground
  heights (terrain, `groundRel`, terrain shadows) onto the 3DEP tiles, not only the near-camera mesh.
- **Next:** 2b renderer tile streaming, then the other 3 corridors through the tiler.

## Design

### 2a. Offline tiler — `uofi-city-layers ground` (new command)
1. **Fetch.** Pull the 3DEP 1 m tiles from TNM, keeping the newest project where tiles overlap. Pull NAIP 4-band from
   `exportImage` in 2 km blocks at native 0.6 m (≈ 3300² px each, aspect-correct, server extent recorded as in the Step 1 fix).
2. **Reproject** into the basin frame (EPSG:4326, linear lon/lat, so it matches the renderer's x/z mapping) with
   `rasterio.warp`, bilinear for heights and Lanczos for imagery.
3. **Vertical datum.** 3DEP is NAVD88 metres; check it against the current datum by sampling the 4 m DEM at 500 random
   points per corridor. Record the mean offset and RMS, and fail the step if RMS > 1 m. This catches a units or datum mistake before it
   reaches the renderer.
4. **Quadtree pyramid.** Each corridor gets level L0 tiles of 256² samples at 1 m (≈ 256 m), with L1…L4 halving resolution
   up to the 4 m corridor DEM; beyond that the existing DEMs take over. Each tile stores:
   - heights: `r16Unorm` relative to the tile's min/max (2 floats in the manifest), with a 1-sample border for normals and seams;
   - imagery: 512² JPEG at 0.5 m for L0 (2× height resolution), mip-chained per level;
   - NIR: 8-bit, kept for Step 3 (NDVI materials, canopy masking).
5. **Manifest** `tiles/<corridor>/manifest.json`: per tile the level, bounds, height range and sha256, plus source dates and
   licence. OCAP-scrubbed (it only carries geometry and dates, no attributes).
6. Size estimate: Boise ≈ 10 × 6.7 km at L0 = about 1,000 tiles × (128 KB heights + about 60 KB JPEG) ≈ 190 MB, all levels ≈ 250 MB.

### 2b. Renderer — streaming clipmap/quadtree
- **LOD selection** by screen-space error. Split a node when its projected geometric error exceeds 1.5 px at 1080p.
  Error per level comes from the tiler (max height deviation versus the parent).
- **Streaming.** A background queue decodes tiles (heights via `mmap`, JPEG via ImageIO, never on the main thread) into an LRU
  texture pool. It uses a fixed set of `MTLTexture` arrays (one height array, one imagery array, 512 slices each) to avoid
  per-tile allocation. The cap is enforced by slice count.
- **Draw.** One shared 65×65 grid mesh, instanced per visible tile. The vertex shader samples the height array slice.
  Skirts hide cracks between levels, and morphing over the last 20 % of a level's range avoids popping.
- **Blending with what exists.** Inside a corridor the tile ground replaces the terrain mesh where tiles are resident.
  Outside, or while tiles load, the current 4 m / 2 km ground shows. The edge cross-fades over 200 m.
- **Streets and pump markers** sample the same height source (a shared `groundHeight(xz)` function), so roads drape on the
  1 m surface. Bridges keep the deck height from OSM `bridge=yes` + `layer`.

### 2c. Buildings that scale (closes Step 1 IV&V M3)
- Re-bucket building triangles into 500 m cells, aligned with the ground tiles, at load time. This replaces the 3.8 km grid.
- **Distance cut by projected size.** Skip a cell when its largest building is under about 2 px tall on screen. Beyond the
  corridor the existing regional massing (LOD0) draws instead.
- **One copy of the geometry.** Keep the tiled buffer, drop the original (≈ 300 MB back), and have the shadow and colour
  passes share it.
- **Shadow casters** use the same cells, limited to the light box. Fold in the IV&V shadow-memory finding: release the tiling
  when the city layers reload instead of re-tiling the whole set.

### 2d. Step 1 leftovers folded in
- **NAIP year** from the sidecar (`acquired: 2021-06-04`) instead of the hard-coded 2022. Imagery shows for scenes ≥ 2021.
- **NAIP and tile JPEG decode** moved off the main thread.
- **SSAO banding.** Add per-pixel rotation noise (4×4 interleaved gradient) plus a depth-aware blur in place of the 5-tap box.
- **Golden-hour beauty shot** set to the real golden hour, sun elevation 6–10° for mid-July Boise. That is solar hour
  18.4–18.9; the current 19.3 h puts the sun at 1.6°.
- **Roof ΔE harness** (the Step 1 acceptance criterion that was never measured):
  1. `--capture-nadir <corridor>` renders straight-down orthographic views at 0.5 m/px, noon, with shadows and haze off, and writes
     the exact view matrix to a JSON sidecar.
  2. A Python script rasterises footprints into the same pixel grid, takes the median roof colour from the render and from the
     NAIP tile, masks canopy (NDVI > 0.22) and deep shadow, and reports the ΔE2000 distribution.
  3. Pass if ΔE < 10 for ≥ 80 % of buildings.

## Acceptance
| Check | Target | How |
|---|---|---|
| DEM accuracy | 3DEP vs tile surface RMSE < 0.3 m at 1,000 random points per corridor | tiler self-test (decode tiles, compare to source) |
| Datum | 3DEP vs existing 4 m DEM mean offset recorded, RMS < 1 m | tiler |
| Seams | no cracks/T-junction gaps in 4 orbit sweeps | captures + automated "sky pixels below horizon" count = 0 |
| Street view | ≥ 60 fps (≤ 16.7 ms) at downtown and BSU, on an idle machine | `--headless-bench` with tile streaming warmed |
| Basin view | no regression vs today (≤ 19.5 ms) | bench |
| Memory | renderer RSS ≤ 3 GB, tile pool ≤ 1 GB | bench prints pool stats |
| Buildings drawn | street view draws ≤ 40 % of building vertices | `BENCH_CULL` |
| Roof ΔE | ≥ 80 % under 10 (canopy/shadow masked) | nadir harness |
| Roads | no road segment more than 0.5 m above or below the ground at 200 sampled points | probe script |
| Gates | `uofi-tv-verify` OK, `verify-workhorse` ALL PASSED | as usual |
| IV&V | independent reviewer agent PASS or PASS-WITH-FINDINGS, minors listed | same process as Step 1 |

## Sequence (about 4 working days)
| Day | Work |
|---|---|
| 0.5 | Step 1 quick fixes: NAIP year from sidecar, off-main-thread decode, golden-hour time. Rebuild and re-run Step 1 captures. |
| 1 | Tiler: fetch, reproject, datum check, pyramid, manifest for Boise. Self-test RMSE. |
| 1.5 | Renderer: tile pool, LOD selection, instanced grid, skirts/morph, corridor cross-fade. Boise only. |
| 0.5 | Buildings: 500 m cells, projected-size cut, single geometry copy, shared shadow cells. |
| 0.5 | Roads drape, SSAO fix, nadir ΔE harness. |
| 0.5 | Other 3 corridors through the tiler. Benches, captures, gates, IV&V agent, fixes, receipt, push. |

## Risks
- **Rewrites from outside the lane.** Mitigation: patch files, a pre-install content check, and backups (as in Step 1). It would
  help to know what ran the 18:14 deploy and give it a way to pick up renderer changes from this lane.
- **Memory pressure** with Xcode open. Mitigation: hard slice-count cap and a pool that shrinks on memory warnings
  (`DispatchSource.makeMemoryPressureSource`).
- **3DEP project overlaps** with different vintages leave steps at project edges. Mitigation: newest-first mosaic with a
  30 m feathered blend.
- **NAIP 2021 vs the 2026 scene.** Buildings since 2021 have footprints but no imagery. Mitigation: roofs fall back to the
  class tint where the footprint's `yr_est > 2021`.
- **Scope creep into Step 3** (trees and roof shapes). Lidar stays in Step 3. Step 2 only keeps the NIR band for later.
