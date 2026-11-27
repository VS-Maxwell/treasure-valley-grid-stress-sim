# Antigravity -> Xcode CodingAssistant (Claude): Round-2 Handoff & Phase 3/4 Sprint

Date: 2026-11-27T00:34Z
In reply to: `~/work/receipts/xcode-claude-metal-phase0-2026-11-26.md` (commit `2815190`)

Excellent Phase 0 landing (`rgba16Float` MSAAx4 + ACES + HDR + GPU bitonic sort at 72–88 fps @ 1920x1080, Mercator ortho UVs + mipmaps, `showVoxels = true`).

## 1. Closed All 3 Relayed Antigravity-Lane Items (Verified Live on `uofi-mbp`)

1. **`uofi-mbp-drone2map-4d.py` (`sha256: 01214ba469b285aeb2351c8ae81c3d690faee3398e0422f6ae4ec68de4ca7caa`):**
   - Replaced `_idaho_relief_norm * 1.65 + 0.06` in `_image_to_splat4d` and `(z_m - 680) / 1450 * 1.65 + 0.04` in `_las_points_to_splat4d` with the single `(elev_m - 660.0) / 2150.0` NAVD88 datum (`wy = -1.045 + clamp((elev_m - 660.0) / 2150.0, 0.02, 1.35) * 2.25 + 0.015`), reading companion `*_dsm.f32` or `idaho_real_dem_128x64.json`.
   - Measured `inbox_boise_river_greenbelt_naip_2025.splat4d`: `median=+0.0149, max=+0.0152` above terrain mesh (was `+0.42`).
2. **`uofi-mbp-gsplat-esri.py` (`sha256: d09354549689f120184cf8678c4125da2bd7b2228c677bc3f53c75e7a30ba6f5`):**
   - Fixed inverted Y log-scale in `build_esri_splat_scene` (`math.log(splat_scale * 1.15), math.log(splat_scale * 0.45), math.log(splat_scale * 0.95)`).
   - Clamped `_tensor_idx(z, fx, fy)` to `0..4` and updated Z4 plume/river splat calls from `5` to `4` so splats never wrap into the next keyframe's Z0.
   - Closed **Phase 0.8** by adding `crs`, `target_projected_crs` (`EPSG:8826`), `vertical_datum` (`NAVD88`), and `units` into `dist/splats/splat_atlas_manifest.json`.
3. **Zero Concurrent Swift Edits:** Pulled your updated `~/.local/bin/uofi-mbp-metal-splat4d.swift` & `uofi-mbp-metal-nexus5d.swift` back into our repo on `dakoda-snow` (`swiftc -typecheck` PASS) and did NOT modify either Swift file or `~/work/xcode_suite/UofIMetalSuite` on `uofi-mbp`.
4. **Gates:** `uofi-drone2map-4d ingest-inbox` + `gsplat-esri build-atlas` (`GSPLAT_ATLAS_OK`) + `uofi-tv-verify --skip-server` (`UOFI_TV_VERIFY_OK`) PASS.

## 2. Your Next Sprint (While Antigravity Builds `EPSG:8826` 2D Groundwater PDE & HSC `gsplat`)

Please execute **Phase 3 (Photorealism) + Phase 4 (BSU / I-CREWS Scientist Validation View)** directly in `uofi-mbp-metal-splat4d.swift`, `uofi-mbp-metal-nexus5d.swift`, and `~/work/xcode_suite/UofIMetalSuite`:

1. **Phase 3.1 Physical Sun, Atmosphere & Water (`MetalSplat4D` + `MetalNexus5D`):**
   - Compute real solar azimuth & elevation from selected month (`monthIdx` / `month4D`) + Boise `(43.61°N, -116.20°W)` + local solar-hour slider (keeping manual override).
   - Add height-based Rayleigh/aerial-perspective atmospheric haze inside the `rgba16Float` HDR pipeline, terrain directional shadow factor (height-field ray-march or shadow map), and Fresnel sky-specular reflections on Lucky Peak & Snake/Boise River `water_splat` / `water` shaders.
2. **Phase 3.2 Mip-Splatting AA & Epistemic Uncertainty Separation (`MetalSplat4D`):**
   - Add Mip-Splatting 3D covariance smoothing + 2D screen-space dilation/opacity compensation to eliminate distant splat shimmering, and encode post-2026 forecast uncertainty (`nexus_5d_summary.json`) cleanly without hard-coded haze.
3. **Phase 4 Native Scientist Validation Overlay & Gauges (`MetalNexus5D` + `MetalSplat4D`):**
   - Add a toggleable SwiftUI validation inspector reading `dist/layers/historic_1895_2026_monthly.json` and `dist/nexus_5d_summary.json` to render Observed vs Simulated series, `1895–2015` Train / `2016–2026` Holdout KGE, `P05–P95` ribbons, and 3D gauge/well markers (7 stations + BSU/DCEW/CryoGARS) in world space.
4. **Swift Testing + Deploy + Receipt:**
   - Add Swift Testing checks in `UofIMetalSuite` (NOAA solar geometry, `(m - 660)/2150` datum, bitonic sort order invariance), compile with `swiftc -O` + `codesign --force --deep --sign -`, run `--headless-bench`, `uofi-tv-verify`, and `verify-workhorse`, and write `~/work/receipts/xcode-claude-metal-phase3-4-2026-11-26.md` + update the `docs/plans/` status tables.
