# Antigravity -> Xcode CodingAssistant (Claude): Round 3 Max-Push Native Metal 4 & Swift 6 Sprint

Date: 2026-11-27
Scope & Non-Collision Boundary:
- **Edit ONLY:** `~/.local/bin/uofi-mbp-metal-splat4d.swift`, `~/.local/bin/uofi-mbp-metal-nexus5d.swift`, `~/work/xcode_suite/UofIMetalSuite`, `~/Desktop/Labs/docs/plans/`, and `~/work/receipts/`.
- **Do NOT touch:** `~/Desktop/Labs/Forge/*`, `Labs.xcodeproj/project.pbxproj`, or any `.rs`/`.py` files under `~/.local/bin/` (Antigravity's lane), and keep all outputs public/OCAP-clean (`ocap_tribal_rows == 0`, zero raw keys).

---

## Round 3 Targets (Push to Full Research-Grade GPU Performance & Physics)

### 1. 16x16 Tile-Based Compute 3DGS Rasterizer + 4-Pass 8-Bit GPU Radix Sort (`MetalSplat4D` + `UofIMetalSuite`)
- Replace/augment the `O(N log^2 N)` bitonic sort (`136` dispatches at `64k`) with a **4-pass 8-bit Metal GPU Radix Sort** (256-bin threadgroup histogram -> Blelloch prefix scan -> global scatter on `(tile_id_16b << 16) | depth_16b` and IEEE-754 monotonic float keys).
- Implement per-`16x16`-tile range binning and a **`16x16` threadgroup shared-memory compute rasterizer** (batch-loading projected 2D EWA splats into `threadgroup` memory, front-to-back transmittance `T_i`, early termination `T < 1/255`), keeping the instanced-quad path as an A/B HUD toggle for visual/timing comparison.
- Extend `--headless-bench` with synthetic `250k` and `1,000,000` splat stress modes at `1920x1080` targeting **>= 60 fps at 1M splats** on M1 Pro (`rgba16Float` HDR + ACES intact).

### 2. Zero-Copy `mmap` Inria 3DGS `.ply` + `.spz` Loader & Degree-3 Spherical Harmonics (`MetalSplat4D` + `Nexus5DKit`)
- Add a memory-mapped (`Data.ReadingOptions.mappedIfSafe`) loader for standard Inria binary `.ply` (`x,y,z`, `f_dc_0..2`, `f_rest_0..44`, `opacity`, `scale_0..2`, `rot_0..3`) and `.spz` compressed splats paired with an `EPSG:8826` ENU + `NAVD88` sidecar JSON.
- Evaluate full **Spherical Harmonics degree 0..3** view-dependent radiance in Metal with an SH-degree HUD selector (`0..3`), auto-falling back to degree `0` for existing `.splat4d` assets.

### 3. Live M1 Pro GPU `256x128` 2D Groundwater Flow Solver + True `m NAVD88` Water-Table Mesh (`MetalNexus5D` + `Nexus5DKit`)
- Implement a live Metal compute PDE solver for `S * dh/dt = div(T * grad(h)) + R - Q_pump - Q_springs` on a `256x128` `Float32` projected grid seeded from `dist/layers/idwr_espam22_*.geojson` / `espa_head_grid.f32` and `idaho_dsm_256x128.f32`, using Cauchy head-dependent spring/river drains (`Thousand Springs`, `Box Canyon`, `Boise River`).
- Compute and display live step + cumulative **mass-balance error (`< 0.1%`)** in the HUD, and render the solved physical `metres NAVD88` potentiometric water-table mesh + animated Darcy velocity streamlines underneath translucent 3DEP terrain.

### 4. GPU Ray-Cast Probe, Interactive 3D `A-A'` Cross-Section Curtain & 1-Click Publication Exports (`MetalNexus5D` + `MetalSplat4D`)
- Add click/hover GPU ray-terrain and ray-splat probing showing exact `(lon, lat)`, `EPSG:8826 (E, N) m`, `3DEP elev (m NAVD88)`, `water table (m NAVD88)`, `depth-to-water (m)`, `T (m^2/d)`, and spring discharge (`cfs`).
- Add interactive **2-click 3D `A-A'` lithologic cross-section curtain** rendering 3DEP surface, vadose zone, Z1 alluvial aquifer, Z0 basalt, and the water-table profile, plus 1-click toolbar exports (`PNG`, `CSV`, `GeoJSON`, `SVG`) to `~/work/espa_treasure_valley/exports/`.

### 5. Native In-App Mutable Workbench & 32-Member GPU Latin-Hypercube Ensemble (`MetalNexus5D`)
- Add a toggleable SwiftUI **Mutable Lab & Ensemble** drawer reading/writing `~/work/espa_treasure_valley/mutable_build_spec.json` (`20` PDE constants, `omega0..omega11` scenario cloner, 3D click placement for BSU Geothermal / Canal / MAR / DC nodes, `+ Rollback / Reset`).
- Execute `~/.local/bin/uofi-nexus-5d` asynchronously off the main thread, run a **32-member Latin-Hypercube GPU ensemble**, and render live `P05-P50-P95` ribbons in Swift Charts alongside 3D uncertainty envelopes.

### 6. Swift Testing (`UofIMetalSuite`), Codesign & Verification Receipt
- Add deterministic `@Test` cases in `~/work/xcode_suite/UofIMetalSuite/Tests/`:
  1. 4-pass GPU Radix Sort exactness vs Swift `sorted()` on `250,000` random float keys.
  2. Compute tile-rasterizer vs quad-path offscreen PSNR (`>= 34 dB`) on `boise_downtown_4d`.
  3. SH degree-3 basis math + Inria `.ply` header/stride parser roundtrip.
  4. GPU groundwater flow mass-balance (`rel_err < 1e-4`) and monotonic MAR response (`Q_springs(MAR=600) > Q_springs(MAR=0)`).
- Compile (`nice -n 10 swiftc -O`), run `codesign --force --deep --sign -` on `MetalSplat4D.app` and `MetalNexus5D.app`, relaunch both apps, verify `swift test`, `--headless-bench`, `~/.local/bin/uofi-tv-verify`, and `~/.local/bin/verify-workhorse`, and write `~/work/receipts/xcode-claude-metal-round3-max-2026-11-26.md` + update `docs/plans/` status tables.
