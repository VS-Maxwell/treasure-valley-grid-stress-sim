# Making the Treasure Valley scenes look real — plan

Date: 2026-11-27. Based on the current `--capture-beauty` output and keyless data checks run today.

## Where it stands
The scene now has real *data*: 103k measured building footprints, 24k OSM streets, 41k IDWR pump sites/wells, 4 m corridor
orthos, solar lighting, HDR + ACES, bloom. It still reads as a GIS visualization, not a photograph, for five reasons:

| Gap | Why it looks fake |
|---|---|
| Buildings cast no shadows | only the terrain height field is shadowed; a city without building shadows looks flat |
| Flat-coloured boxes | walls/roofs are one tint per occupancy class; real roofs are gravel, metal, shingle, solar |
| 2 km basin DEM / 4 m corridor DEM | ground is smooth; no curbs, berms, canal banks, river terraces |
| No trees | Boise's North End and Greenbelt are mostly canopy; the scene has none |
| Static water | river and reservoir don't follow real stage, flow or reservoir elevation |

## Data — all keyless (checked 2026-11-27)
| Source | What | Boise corridor | Key? |
|---|---|---|---|
| USGS 3DEP 1 m DEM (TNM API) | bare-earth elevation | 7 tiles | no |
| USGS 3DEP lidar point clouds (LAZ) | ground, buildings (class 6), trees (3–5), water | 78 tiles | no |
| NAIP via USGS ImageServer | 0.3 m, 4 bands incl. near-infrared | full coverage | no |
| USGS Water Data / NWIS IV | live flow & stage (e.g. Boise R. at Glenwood 242 cfs now) | all gauges | no (optional api.data.gov key raises rate limits) |
| USBR Hydromet | reservoir elevation & storage | Lucky Peak, Arrowrock, Anderson Ranch | no |
| NRCS SNOTEL | snow water equivalent | basin stations | no |
| Esri Living Atlas | USA Structures, OSM streets | already fetched | user's Esri key (already on disk) |

**API keys on Google Drive: not needed, and please don't sync them here.** This endpoint's `no-forge-cloud-creds` gate fails if
Drive credentials exist on the Mac. If a USGS/api.data.gov key is ever wanted for higher rate limits, copy just that key file
through `~/transfer/inbound/` into `~/.config/usgs/api_key` (chmod 600). Google Photorealistic 3D Tiles would need a Google Maps
key and their terms forbid caching/redistribution, so they are not in this plan.

## Plan, in order of visual payoff per hour

### Step 1 — Shadows, roofs, ambient occlusion (2–3 days, data in hand + NAIP)
- **Directional shadow map** (cascaded, 3 cascades, 2048²) rendered from the solar sun for buildings, terrain and grid;
  sampled with PCF in every pass. Biggest single realism gain; golden-hour shadows across downtown.
- **Roof colour from imagery**: when loading a footprint, sample NAIP (0.3 m) inside the polygon and use the median as roof
  albedo; walls get a facade material per occupancy (brick, stucco, glass curtain wall for > 30 m commercial).
- **SSAO** (screen-space ambient occlusion, half-res) so building bases, street canyons and courtyards darken naturally.
- Acceptance: side-by-side with a NAIP nadir crop at the same camera; roof colours within ΔE < 10 for 80 % of buildings.

### Step 2 — Real ground: 1 m DEM + 30 cm imagery near the camera (3–4 days)
- New fetch step in `uofi-city-layers`: 3DEP 1 m DEM tiles and NAIP 0.3 m for each corridor (GeoTIFF via GDAL in `~/venvs/sci`),
  re-tiled to 512² tiles in the basin frame.
- Renderer: **clipmap / quadtree LOD** — 1 m DEM + 0.3 m NAIP within ~2 km of the camera, 4 m corridor data to ~10 km,
  basin data beyond. Tiles stream on a background queue; GPU memory capped at ~1.5 GB.
- Streets drape on the 1 m DEM (no floating/buried ribbons); bridges keep their deck height.
- Acceptance: street-level view at 60 fps on M1 Pro; DEM vertical error vs 3DEP checkpoints < 0.3 m.

### Step 3 — Lidar: trees and true roof shapes (1 week)
- From the LAZ tiles (PDAL in `~/venvs/sci`): canopy height model (first returns − ground) and tree tops by local maxima →
  instanced tree impostors (cone/ellipsoid crowns, NAIP-NIR-driven colour) — roughly 50–100k trees for Boise.
- Building class (6) points → roof height map per footprint: gabled and flat roofs instead of boxes; replaces the USA Structures
  mean height where lidar exists.
- NAIP NDVI (near-infrared) → grass/irrigated-field/dry-sagebrush ground materials.
- Acceptance: tree count within 15 % of the lidar CHM local maxima; roof-height RMSE vs lidar < 1.5 m.

### Step 4 — Live water (2–3 days)
- River surface height and flow speed from **NWIS instantaneous values** (Boise R. Glenwood/Diversion, Snake R. gauges);
  Lucky Peak / Arrowrock water line from **USBR Hydromet** elevation, so the shoreline and exposed bathtub ring are real.
- NHD flowlines for river geometry; water shader adds depth colour, foam at rapids, reflections of buildings (planar for the
  reservoir, screen-space for the river).
- Time slider uses the historic record (1895–2026) where observed; forecast years use the solver series, labelled SIM.

### Step 5 — Atmosphere and finish (2–3 days)
- Physically based sky and aerial perspective (Hillaire 2020 transmittance/multiple-scattering LUTs) replacing the analytic
  gradient; correct blue-hour, haze and inversion looks for the valley.
- Temporal anti-aliasing for thin wires and street edges; optional light depth of field in cinematic mode.
- Night: street lighting along OSM roads (warm points by class), window light by occupancy.

### Step 6 — Real Gaussian splats (as already planned)
- Drone/oblique capture → COLMAP → `gsplat` on HSC → `.ply` with SH3 (loader is already built and tested), dropped into the
  georeferenced scene. This is the step that makes close-ups indistinguishable from photos; Steps 1–5 make everything else
  hold up around them.

## What I'd do first
Step 1 (shadows + NAIP roof colours + SSAO). It needs no new heavy downloads except NAIP crops for the footprints, it is all
renderer work in my lane, and it changes every screenshot. Step 2 next, because the 1 m ground is what everything else sits on.

## Status (2026-11-27)
- **Step 1 delivered, IV&V PASS-WITH-FINDINGS** (receipt `~/work/receipts/step1-photoreal-2026-11-27.md`): sun shadow map
  for buildings (4096², PCF, tiled casters, close range only), NAIP draped on ground + roofs in the 4 corridors (2022+ epochs),
  half-res SSAO, thin street-scale power lines, frustum-culled building tiles. Downtown 15.5 ms (was 12.6 without Step 1).
- Open: distance culling/LOD (frustum culling alone still draws 93 % of buildings) moves into Step 2; roof ΔE acceptance
  needs a nadir render-vs-NAIP harness; facades and cascades deferred.
- NAIP fetch fix: the ImageServer keeps pixels square and grows the extent, so the fetcher now asks for the box's aspect and
  records the returned extent.

## Notes
- Performance budget: the downtown view is 20.9 ms today with 103k buildings drawn everywhere; Step 2's culling/LOD has to land
  with Step 1 or the frame time doubles.
- Licensing: 3DEP, NAIP, NWIS, Hydromet, SNOTEL are public domain; OSM is ODbL (attribution in exports); Esri-hosted layers
  follow the user's Esri terms.
