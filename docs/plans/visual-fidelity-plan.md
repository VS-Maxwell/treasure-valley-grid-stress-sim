# Visual fidelity — from "animated GIS" to game-quality photoreal (plan)

Date: 2026-11-27. Prompted by user feedback on the current captures. Their complaints: it looks animated, lines don't look
like lines, mountains are cut off, water flow is confusing, the atmosphere is confusing, and it isn't to scale.
Every root cause below was measured today, not guessed.

## Root causes (measured)
| Complaint | Cause | Evidence |
|---|---|---|
| Not to scale | Vertical exaggeration is **25.9×** at overview, blending to 1× only below camera distance 0.85, so the scale changes as you zoom. North–south is drawn 11 % longer than east–west (11 units for 2.2° of latitude vs 20 units for 6.1° of longitude at cos 43.2°). | `SceneMathMirror.authoredExaggeration = (2.25/2150)/(20/495 016 m)`; `vertScale(camDist:)` |
| Mountains cut off / plateaus | The **basin DEM is wrong**: Shafer Butte reads 1 235 m (USGS 1 985), Boise Capitol 1 002 (826), Lucky Peak dam 786 (863), Thousand Springs 1 025 (878). The corridor DSMs disagree with it by 100–200 m, so corridors sit on raised blocks with walls. The basin ends in a vertical cliff with nothing beyond it. | `dist/drone2map/idaho_dsm_256x128.f32` vs USGS EPQS; corridor DSM edge means |
| Lines don't look like lines | Transmission lines are 300 m-wide emissive ribbons at overview (half-width 0.006 units). | `loadTransmissionGrid` |
| Water confusing | Rivers and canals are wide translucent blue ribbons with animated stripes (HYD3 flow mesh). They look like a chart, not water. | basin overview capture |
| Atmosphere confusing | The sky is a flat analytic gradient, the basin floats in space, and snow-caps render as white blobs that read as clouds. | basin overview capture |
| "Animated" look | Data markers (pumps, wells, facilities, tensor overlays) are drawn into the photoreal view. Surfaces are flat-shaded with saturated tints and lack material detail. | all captures |

## Principle: two modes
- **Photo** (default for beauty and fly-throughs): only things that physically exist. Terrain, imagery, buildings, trees,
  real water, real power lines and pylons, sky. No glyphs.
- **Analysis**: the current data layers (flow, pumps, wells, tensor, uncertainty), drawn crisply over a *desaturated* photo
  base, with a legend and units on screen. Scientists switch with one key. Most of the "confusing" comes from mixing the two.

## Status (2026-11-27, night)
- **V1 + V2 (Photo mode, lines, snow, quick sky) installed.** IV&V PASS-WITH-FINDINGS. Receipt `~/work/receipts/v1v2-fidelity-2026-11-27.md`.
  - The basin ground error against USGS is down from 304 m RMSE to about 2 m.
  - True scale everywhere.
  - Thin real power lines; no glyphs in Photo.
- **Next round (fix list from IV&V):**
  - The basin ortho is misregistered by 13–70 km.
  - The brown below-horizon sky and the ring fade.
  - The ring pokes through the basin edges.
  - The ring lacks the shared materials.
  - Colour seams between the corridor and basin imagery.
  - Then water (NHDPlus HR) and the Hillaire sky.

- **2026-11-28, round C installed** (IV&V PASS-WITH-FINDINGS; receipt `~/work/receipts/roundC-smooth-sharp-2026-11-28.md`):
  - Esri basin imagery, correctly registered.
  - Curved horizon.
  - Physically based sky.
  - 0.5–1 m ground across the metro.
  - Roofs fixed.
  - 1440p flight: no runs of hitches (worst run 2 frames, was 53).
  - **Next (round D):**
    - Ground: one seamless ground (no dither or orange band), wires no longer hidden, roads faded over imagery.
    - Buildings: roofs from the 0.5 m tiles, facade materials and windows, roof shapes.

- **2026-11-28, round D installed** (IV&V PASS-WITH-FINDINGS; receipt `~/work/receipts/roundD-buildings-ground-2026-11-28.md`):
  - Buildings: real facades and windows, gable and hip roofs, sharp roofs.
  - Ground: one seamless surface.
  - Night: sky, moon and stars.
  - Space view.
  - **Next (round E):**
    - Calibrated atmosphere (150–200 km visual range) with ray in-scatter.
    - A civil-twilight dusk ramp and night building lighting.
    - Vegetation kept off roofs.
    - GPU headroom.
    - 3D trees from NAIP NDVI plus canopy height.

- **2026-11-28, round E installed** (IV&V PASS-WITH-FINDINGS; receipt `~/work/receipts/roundE-atmosphere-trees-2026-11-28.md`):
  - Calibrated haze (~175 km visual range).
  - 756k 3D trees.
  - A proper dusk.
  - Night lamp pools.
  - Real building heights in Photo mode.
  - **Next (round F):**
    - The far-ground colour seam.
    - The 3 km tree edge.
    - Tree placement and variety.
    - Sharper 50 m ground.
    - Commercial roof materials.

## Workstreams, in order of payoff
### V1 — Ground truth and true scale (biggest single fix)
- Replace the basin DEM with **USGS 3DEP**. The ImageServer is keyless and the 1 arc-second product covers the whole basin.
  Fetch at about 250 m for the basin (about 2048 × 740) plus a 2-degree ring beyond it at about 1 km, so the world continues to
  the horizon instead of ending in a cliff.
- Corridors take their ground from the 3DEP 1 m tiles (Boise done) or 3DEP 10 m exports, and blend into the basin with no walls.
- `groundRel` for buildings, roads and pumps samples the same corrected height.
- **True scale by default:** vertical 1.0×, the same at every zoom. Exaggeration becomes an explicit slider (1–3×) with an
  on-screen label. North–south is drawn isotropic (a view-space z scale of 0.899), so distances and angles are real.
- Acceptance: 20 named points within 15 m of USGS at basin LOD and within 1 m inside 1 m tiles. No vertical walls at corridor
  edges. A measured-distance probe (Capitol → Lucky Peak dam) is within 1 % of geodesic distance.

### V2 — Lines, water, sky, markers (Photo mode)
- **Power lines:** thin antialiased screen-space lines (1–1.5 px) at distance. Up close, real catenary conductors (3 per
  circuit, sag from span length) between pylons on the HIFLD routes, with simple lattice-tower meshes at about 350 m spacing
  where no tower data exists.
- **Water:** river and reservoir surfaces from **USGS NHDPlus HR** area polygons (keyless), draped at the water surface
  from 3DEP.
  - Shader: sky reflection with Fresnel, depth/turbidity colour, and normal-mapped ripples flowing downstream at a speed scaled from NWIS flow.
  - The abstract flow ribbons move to Analysis mode only.
- **Sky and atmosphere:** physically based sky (Hillaire 2020 transmittance + multiple-scattering LUTs) and aerial
  perspective from it.
  - The terrain ring continues to the horizon with Earth curvature.
  - Snow becomes a terrain material driven by elevation, aspect and SNOTEL. No white blobs.
- **Photo mode** hides all glyphs and overlays.

### V3 — Surface detail (the "game" look)
- **Terrain materials** by slope, elevation and NAIP NDVI: sagebrush, dry grass, irrigated field, rock, basalt (Snake
  River Plain). Tiled detail albedo and normal maps fade in below about 2 km, so close views have texture instead of blur.
- **Trees** from lidar canopy height (Step 3), instanced with LOD impostors.
- **Buildings:** roof shape from lidar; facade materials by occupancy (brick, stucco, glass); window grids; ambient occlusion.
- **Temporal anti-aliasing** for wires and street edges, and SSAO with a proper bilateral blur.

### V4 — Imagery sharper than NAIP (optional, licence-dependent)
- **Esri World Imagery** (the user's Esri key) is typically 0.3 m and more recent than NAIP 2021 in metro areas. Use it only
  where the licence permits caching (the export-enabled imagery service). Cache under `cache/`, never `dist/`, with attribution
  in the HUD and exports.
- **Google Photorealistic 3D Tiles** are the only source of true photogrammetric buildings and trees, and they would be the
  biggest jump in realism. But they need a Google Maps Platform key with billing, and Google's terms forbid caching beyond
  temporary use, offline use and data extraction. The scene would have to stream from Google at runtime. That conflicts with
  this endpoint's rules (public Federal/State/Municipal feeds only, no cloud services in runtime loops). **Decision needed
  from the user (and possibly UI IT) before any work.** Default: not used. Local lidar + NAIP + procedural detail (V3) is the
  rules-compliant path to the same look.

## Order of work
1. V1 and V2 (Photo mode, lines, markers) in parallel: two agents, disjoint code regions. Then Step 2b tile streaming
   on the corrected ground.
2. V2 water and sky.
3. V3 terrain materials and TAA; then Step 3 lidar trees and roofs.
4. V4 only after the licence decision.

Each workstream ends with captures (before/after), benches (60 fps at street view), `uofi-tv-verify`, `verify-workhorse`
and an independent IV&V agent review, as in Steps 1 and 2.
