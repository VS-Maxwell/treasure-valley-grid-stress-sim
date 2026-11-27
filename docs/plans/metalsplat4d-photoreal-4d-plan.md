# MetalSplat4D: from procedural splats to photorealistic, georeferenced 4D scenes

Sources: `~/.local/bin/uofi-mbp-metal-splat4d.swift` (1042 lines),
`uofi-mbp-gsplat-esri.py` (947 lines), `uofi-mbp-video-splat.swift`,
`~/work/gsplat_esri_sim/`, `~/work/espa_treasure_valley/dist/splats/`.
Line numbers below refer to those files as of 2026-11-26.

## 1. What it does today (verified)

**Splats are generated, not trained.** There is no 3D Gaussian Splatting
optimization, no camera poses, no structure-from-motion. `build-atlas` places one
Gaussian per pixel of a 112×112 image on a bilinear sample of a 128×64 statewide
DEM (~3.8 km per cell), then pads every scene to exactly 16,384 splats with
procedural buildings, vapor plumes, "foam" spirals and river "shimmer"
(`.py:512-693`). Colors are flat RGB (no spherical harmonics). Heights are
exaggerated ~45×, and the horizontal mapping is plain lon/lat with no projection
(`.py:39-41, 227-232`), so east–west and north–south scales differ by ~10%.

**The renderer projects correctly but composites wrongly.** The vertex shader does
the standard EWA covariance projection (`.swift:169-242`), then draws all splats in
file order with premultiplied "over" blending and no depth sort (`.swift:500-544`).
Overlapping splats therefore blend in the wrong order and pop as the camera moves.
Screen-space sigma is clamped to 1.5–60 px (`.swift:223-224`), there is no
frustum culling, no MSAA, and the color target is non-sRGB `bgra8Unorm`.

**"4D" is mostly animation.** Per frame a compute kernel (`.swift:90-161`):
hides splats whose `emergeYear` is in the future, reads a u8 value from the Nexus
tensor and turns it into a vertical offset/scale change, adds sine-wave wobble to
water, and warps positions through a Lorenz/Rössler/Thomas attractor. The chaos
warp is **on by default** (`chaosMode = 3`, `chaosAmp = 0.22`, `.swift:460-461`)
even though the code calls it experimental. Plume and river splats index stratum
5 of a 5-stratum tensor and wrap into stratum 0 (`.py:628, 690` vs `.swift:796`).

**Lighting is a constant.** One hard-coded sun `(0.45, 0.78, 0.42)`, a fake
Lambert term baked into splat color (`.swift:235-237`), no sky, shadows,
atmosphere, exposure or tone mapping. Background is a flat dark blue.

**Datum mismatch.** Splats normalize elevation as `(m-833.6)/1466*1.25`
(`.py:402-403`); the terrain, building and hydro meshes use `(m-660)/2150`
(`.swift:310, 350, 590`). At 1500 m the two differ by ~0.73 world units, so
splats float above or sink below the terrain.

**Other defects worth fixing regardless of direction**
- `scale_1 = log_scale * 0.5` (`.py:305, 329`) makes the vertical scale *larger*
  (log scale is negative), and the `.splat` export uses a different factor (×0.45).
- Fallback tensor fill of 128 gives a non-neutral state value (0.627) (`.swift:671`).
- `reloadScene` swaps buffers on the main thread while `draw(in:)` reads them
  (`.swift:778-782` vs `853-920`).
- `--headless-bench` times compute only and includes shader compile/file load in
  `t0`; the "120 Hz" in the title is a target, not a measurement.
- `.splat4d` is a private 48-byte format no other tool reads; the `.ply` export
  lacks `f_rest_*`, which some loaders require.
- Esri World Imagery tiles are cached and re-encoded into distributed files; check
  the Esri terms before publishing those artifacts.

## 2. Target

A viewer where each of the four sites (Boise downtown, Kuna/Micron, Lucky Peak,
Thousand Springs) is a **real, trained Gaussian-splat scene in metres with a
recorded coordinate system**, lit by the **actual sun and sky for the chosen date
and time**, whose **time axis is real dates** (2014 → 2018 → 2022 → 2026 → model
years) and whose data overlays (river stage, reservoir storage, well levels,
growth) come from the Nexus/IDWR/USGS series with units and uncertainty shown.

## 3. Plan

### Phase 0 — Correctness and honesty (1–3 days, this Mac)

| # | Change | Where |
|---|---|---|
| 0.1 | Chaos warp **off by default**; move it to a clearly labeled "Art" toggle, never mixed into the data-driven offset. | `.swift:460-461, 141-153` |
| 0.2 | **Depth sort** every frame. Start with a CPU `sort` of (depth, index) on camera change (16k splats is cheap); then a GPU bitonic/radix sort compute pass when scenes grow past ~200k. | new compute kernel + index buffer in `draw(in:)` |
| 0.3 | One vertical datum: store elevations in **metres NAVD88** in every buffer and apply exaggeration once in the vertex shader via a uniform (default 1×). | `.py:402-403`, `.swift:310, 350, 590` |
| 0.4 | sRGB render target, HDR intermediate (`rgba16Float`), ACES/filmic tone map, exposure slider. | `.swift:499, 966` |
| 0.5 | Frustum culling in the vertex shader; raise the 60 px sigma clamp or make it resolution-relative; MSAA ×4 for mesh passes. | `.swift:181-224` |
| 0.6 | Fix `scale_1`, the neutral tensor fill (should be 0.5 → byte 102), stratum-5 wrap, and the reload race (double-buffer, swap in `draw`). | `.py:305, 329`; `.swift:671, 778-920` |
| 0.7 | On-screen FPS + GPU timestamp (`MTLCounterSampleBuffer`); make `--headless-bench` render frames. | `.swift:1021-1030` |
| 0.8 | Record `crs`, `vertical_datum`, `units`, `source`, `license` in `splat_atlas_manifest.json`. | `.py:745-768` |

### Phase 1 — Real geometry from public-domain data (1–2 weeks)

Goal: a textured, georeferenced 3D base that is already "photo-real from above"
and is the initialization for real splats.

- **Elevation:** USGS 3DEP lidar point clouds and 1 m DEMs cover the Treasure
  Valley and the Snake River canyon (public domain). Pull via the 3DEP AWS bucket
  or the Idaho Lidar Consortium. Keep the existing 4 m corridor DSMs
  (`dist/drone2map/*_dsm.f32`) as a fallback.
- **Imagery:** NAIP (60 cm, public domain, 2015/2017/2019/2021/2023 Idaho
  flights) replaces Esri tiles for anything redistributed. The existing 4 m epoch
  orthos (2014/2018/2022/2026) stay as the "4D" texture series.
- **Buildings:** Boise's open 3D building footprints (`dist/layers/boise_buildings_3d.json`,
  `esri_usa_structures_3d.json`) already exist; extrude from lidar-derived heights
  instead of `h_m*0.032`.
- **Projection:** work in a local ENU frame in metres centered on each site, with
  the origin stored in **EPSG:8826 (Idaho Transverse Mercator, NAD83(2011))** or
  EPSG:6340 (UTM 11N). Reproject NAIP/3DEP with GDAL (`~/venvs/sci` has rasterio).
- **Output:** a textured mesh per site (glTF) and a splat initialization: one
  Gaussian per lidar point with covariance from local point density (the
  "point-cloud init" used by 3DGS), SH degree 0 from the orthophoto.

### Phase 2 — Real Gaussian splatting (2–4 weeks, HSC A6000s)

- **Trainer:** `gsplat` (Apache-2.0, nerfstudio project) on `hsc` via podman;
  it fits two RTX A6000s comfortably. Avoid AGPL trainers.
- **Views:** 3DGS needs many overlapping photos. Nadir orthos alone give a flat
  result. Options, in order of realism:
  1. **Drone capture** of the four sites (Part 107 pilot, 2–3 orbits at 60–120 m,
     80% overlap). `uofi-mbp-video-splat.swift` already extracts sharp keyframes;
     feed them to COLMAP/GLOMAP for poses, then gsplat.
  2. **Oblique imagery** licensed from the state (Nearmap/Vexcel) where available.
  3. **Synthetic views** rendered from the Phase 1 textured mesh — gives a clean
     splat of the mesh, no new detail; useful as the 2014/2018/2022 epochs where
     no oblique photos exist.
- **Export:** standard Inria `.ply` with SH degree 3 (`f_dc_*`, 45 `f_rest_*`)
  so SuperSplat, nerfstudio, Polycam and web viewers load it; also `.spz`
  (Niantic, MIT) for size. Keep `.splat4d` only as an app cache.
- **4D:** two viable routes.
  - *Keyframe splats:* one trained scene per epoch, aligned in the same ENU frame;
    cross-fade by date with a change mask (buildings that appear between epochs
    fade in at their permit date from `boise_high_impact_permits.json`).
  - *Deformation field:* 4DGaussians / Deformable-3DGS style (MIT/Apache) trained
    jointly across epochs — better continuity, needs the same camera rig per epoch.
  Start with keyframes; that already gives a real "2014 → 2026" Boise.

### Phase 3 — Photorealistic rendering (2–3 weeks, this Mac)

- **View-dependent color:** evaluate SH degree 3 in the vertex shader.
- **Anti-aliasing:** Mip-Splatting style 3D smoothing filter + opacity
  compensation instead of the fixed +0.35 px² dilation (`.swift:216-218`).
- **Sun and sky from the date:** compute solar azimuth/elevation from site
  lat/lon and the 4D timestamp (NOAA SPA or SunCalc algorithm); Hosek–Wilkie or
  Preetham sky as environment; this ties "4D" to lighting that scientists will
  recognize (winter sun angle, summer haze).
- **Atmosphere:** aerial perspective / height fog from Bruneton or a simple
  Rayleigh–Mie approximation; it is the single largest realism gain for
  basin-scale views.
- **Shadows:** cascaded shadow maps for mesh layers (terrain, buildings, water);
  splats receive shadows via the terrain depth; baked ambient occlusion from
  lidar for splat opacity.
- **Water:** planar reflection for Lucky Peak reservoir and screen-space
  reflections for the Boise River; wave spectrum (Gerstner/FFT) driven by wind
  from the Nexus atmosphere stratum instead of `sin(pos.x*6 - t*3.4)`.
- **Snow:** snowline from SNOTEL SWE for the selected month, not `sin(t)`.
- **Performance:** keep 60 fps on M1 Pro at 1.5 M splats by sorting on the GPU,
  culling tiles, and moving file loads off the render thread; measure with GPU
  timestamps, not the window title.

### Phase 4 — Useful for Boise and Treasure Valley scientists (ongoing)

- **Georeferenced exports:** `.ply`/`.spz` in ENU with a sidecar
  `georef.json` (origin lon/lat/height, EPSG, vertical datum); **Cesium 3D
  Tiles** (glTF with the Gaussian-splat extension) so ArcGIS Pro / CesiumJS users
  can load the scenes; GeoTIFF/NetCDF for any gridded overlay.
- **Data overlays with units:** river stage (USGS 13206000), reservoir storage
  (USBR Hydromet), well levels (IDWR), COMPASS growth; colour ramps with legends
  and units, time axis in real dates, OBS vs SIM clearly separated.
- **Uncertainty shown, not hidden:** ensemble spread → transparency or hatching;
  future years get a visible "projection" treatment driven by the Nexus p05/p95,
  not a hard-coded fog constant (`.swift:137-138`).
- **Validation view:** overlay gauge/well locations and the observed series next
  to the modelled one; show KGE for the current scene.
- **Provenance:** every scene carries source, license, capture date, training
  metrics (PSNR/SSIM/LPIPS on held-out views), and a SHA-256, matching the
  endpoint's release workflow.

## 4. Acceptance criteria

| Item | Measure |
|---|---|
| Geometry accuracy | ≤ 1 m RMS horizontal, ≤ 0.5 m vertical vs 3DEP control points at each site |
| Photorealism | PSNR ≥ 27 dB, SSIM ≥ 0.85, LPIPS ≤ 0.2 on held-out drone views (Phase 2) |
| Compositing | No order-dependent artifacts: frame hash identical after shuffling splat order |
| Lighting | Sun position within 0.5° of NOAA SPA for site/date/time |
| Time axis | Every splat/overlay keyed to an ISO date; epochs match imagery capture dates |
| Interop | Scene loads in SuperSplat, nerfstudio viewer and CesiumJS without conversion |
| Performance | ≥ 60 fps at 1.5 M splats, 2560×1600, measured by GPU timestamps on M1 Pro |
| Honesty | No chaos warp, sine wobble or invented year in any "data" layer; art effects clearly labeled |

## 5. Suggested order of work

1. Phase 0 (fixes) → ship immediately; it makes today's scenes correct.
2. Phase 1 for Boise downtown only, as the pilot.
3. Phase 3 lighting/sky (independent of data; large visual gain).
4. Phase 2 with a drone capture of Boise downtown; expand to the other sites.
5. Phase 4 exports and validation as each site lands.

## 6. Status (2026-11-26)

Phase 0 is deployed on the workstation; see `~/work/receipts/xcode-claude-metal-phase0-2026-11-26.md`.

| Item | Status |
|---|---|
| 0.1 chaos off by default | done (Antigravity) |
| 0.2 depth sort | done: CPU sort (Antigravity), then GPU bitonic sort each frame (Claude) |
| 0.3 single datum + exaggeration uniform | done; ground splats now within 0.01–0.07 units of the mesh (was ~0.7); `inbox_*` scenes from `drone2map-4d.py` still on a third normalization |
| 0.4 HDR + ACES + exposure | done (rgba16Float, MSAA×4, sRGB drawable) |
| 0.5 frustum cull, sigma clamp, MSAA, Mercator UVs, mipmaps | done |
| 0.6 neutral byte, race, `scale_1`, stratum wrap | neutral byte and race fixed; `scale_1` and stratum-5 wrap still open in `gsplat-esri.py` |
| 0.7 GPU timing + rendering bench | done: 67,584 splats, 1920×1080, 11–14 ms GPU/frame (72–88 fps) on M1 Pro |
| 0.8 CRS/units in manifest | open |

Next: Phase 1 (3DEP + NAIP geometry) and Phase 2 (`gsplat` training on HSC) are assigned to the Antigravity lane.

### Phase 3 / 4 status (2026-11-26, later the same day)

| Item | Status |
|---|---|
| 3 sun and sky from date/time | done: solar position from 4D month + solar hour at Boise; analytic sky with sun disc; dusk/night response |
| 3 atmosphere | done: height-dependent aerial perspective (haze slider) |
| 3 shadows | done: 16-tap height-field directional shadows on terrain, buildings, water, splats |
| 3 water | done: Fresnel sky reflection + shadowed sun specular; aerated rapids |
| 3 Mip-Splatting | done: 3D filter + 0.1 px² 2D filter with opacity compensation |
| 4 uncertainty shown, not hidden | done: fade driven by calibration p05/p95 bands; HUD states band and how many stations sit at the clamp |
| 4 validation view | done: Charts drawer (observed vs simulated, train/holdout, ribbons, KGE) + station markers; `--validation-report` reproduces the solver's KGE for all 7 stations |
| 3 SH view-dependent colour, 3 GPU radix for >1 M, 4 exports (.ply/.spz/3D Tiles) | open — wait on real trained scenes (Phase 2) |

Cost: < 1 ms per frame; 12.2 ms (82 fps) at 1920×1080 MSAA×4 on M1 Pro. Receipt: `~/work/receipts/xcode-claude-metal-phase3-4-2026-11-26.md`.

### Round 3 status (2026-11-26, late)

| Item | Status |
|---|---|
| GPU radix sort | done: 4-bit LSD radix, 16-bit log-depth keys, 4 passes; 1M keys 3.7 ms; bitonic retired |
| Indexed 4-vertex splat quads | done: 1M synthetic splats 35.4 → 23.3 ms (28 → 43 fps) |
| 16×16 tile compute rasterizer | open — needed to reach 60 fps at 1M (quad path is fragment/vertex bound) |
| Inria .ply loader + SH degree 3 + georef sidecar | done (Kit + app, tested); `.spz` deferred |
| Click probe + PNG/CSV/GeoJSON exports | done; cross-section curtain and SVG open |
| Interop exports (.ply/.spz/3D Tiles out) | open — waits on trained scenes |

Receipt: `~/work/receipts/xcode-claude-metal-round3-max-2026-11-26.md`.

### Polish sprint status (2026-11-26, night)
- **Camera bug fixed in both apps:** the view matrix rotated by −pitch, placing the eye under the terrain (mirrored basin) in every
  prior screenshot. Standard `Rx(pitch)` now; beauty captures inspected.
- Done: 4 m corridor orthos (16 slices, year cross-fade) + 128² micro-DSM meshes, HIFLD 230–500 kV catenary ribbons, half-res bloom,
  spring camera + 3 tours, Smoked Crystal 3-zone chrome with 15 px floor and Tab cinematic, `--capture-beauty` (4 + 1 PNGs),
  xcodebuild Release pipeline. Receipt: `~/work/receipts/polish-autorun-2026-11-26.md`.
- Open: contact AO, snow/shoreline, SH/export items from Round 3, tile rasterizer, MetalNexus5D chrome/HDR parity.

### City context (2026-11-26, late night) — "the rest of the city, the streets and the pump sites"
- New fetcher `tools/city-layers` (installed as `uofi-city-layers`): per corridor, **USA Structures** footprints with measured
  HEIGHT (FEMA/ORNL, public domain; via Esri Living Atlas with the user's key), **OpenStreetMap streets** (ODbL, footways excluded),
  **IDWR Water Right Points of Diversion** (pumping sites, cfs) and **IDWR Wells** (gpm, depth, static water level). Output
  `dist/layers/city/*.geojson` + `city_manifest.json` (sources, licenses, SHA-256, OCAP-excluded rows). Fetched: 73,031 buildings,
  16,529 streets, 8,644 PODs, 7,260 wells across the four corridors (Boise alone: 32,724 / 7,858 / 3,543 / 1,991).
- Finding: the previous `esri_usa_structures_3d.json` was **generated**, not fetched (1,200 square rings tagged
  `Kuna_Meta_Corridor`, `yr_est: 2024`); the downtown BLD3 mesh had 3,600 buildings at an exaggerated scale.
- Renderer: footprints ear-clipped and extruded at measured height on the corridor micro-DSM (walls with window pattern, roofs by
  occupancy class); streets as width-by-class ribbons; PODs/wells as rate-scaled markers (magenta = ground water, blue = surface,
  orange = wells); click-probe reports the nearest POD/well (right number, owner, rate, depth). Legacy towers/ribbons hide at
  street level. Cost: +5 ms per frame at the downtown camera with all 73k buildings.
- Camera: close-range mode (zoom to 250 m, near plane scales with distance), street-level presets (Downtown, Boise State campus,
  Lucky Peak Dam, Micron) that switch to **true 1× vertical scale** and orbit a ground point; basin presets return to the authored ≈26×.
- Verified by inspecting `--capture-beauty` output (downtown golden hour, Lucky Peak noon).
- Not done: building heights from OSM where USA Structures lacks them (10 % of footprints use occupancy defaults); municipal
  water-utility pump stations (not public data — IDWR PODs/wells are the public record of pumping); MetalNexus5D does not draw
  the city layers yet.
- Heights follow-up (later): `osm_buildings` layer + `fill-heights` (OSM height/levels → per-class median → default); OSM
  coverage is thin in Boise (30 of 3,374 gaps), so the class median carries the rest. MetalNexus5D city layers were ported by the
  other agent; not duplicated here.
