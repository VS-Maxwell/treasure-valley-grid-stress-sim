# Bounded Stage 2+3 Visual Polish & Smoked Crystal 2.0.0 Sprint

Date: 2026-11-27 · Mission: `uofi-xcode-polish-autorun-20261126`
Targets: `~/.local/bin/uofi-mbp-metal-splat4d.swift`, `~/.local/bin/uofi-mbp-metal-nexus5d.swift`, `~/work/xcode_suite/UofIMetalSuite`
Do NOT touch: `~/Desktop/Labs/Forge/*`, `Labs.xcodeproj/*`, `.rs`/`.py` files. Zero OCAP/tribal data; no remote git push needed unless separate.

## Deliverables (Build via `xcodebuild` + Deploy Signed `.app`s)

### 1. High-Res 16-Slice 4D Corridor Orthos + 128x128 Micro-DSMs + 3D 500 kV Grid
- In both `MetalSplat4D` and `MetalNexus5D`:
  - Load all 16 `1024x1024` corridor epoch JPEGs (`boise_downtown_4d`, `kuna_micron_dc_4d`, `lucky_peak_dam_4d`, `thousand_springs_4d` x `epoch_{2014,2018,2022,2026}`) from `~/work/espa_treasure_valley/dist/drone2map/` + bboxes from `drone2map_manifest.json` into a mipmapped `MTLTexture` `type2DArray` (`rgba8Unorm_srgb`, `8x` aniso).
  - Smoothly cross-fade adjacent epochs (`2014 -> 2018 -> 2022 -> 2026`) from the active 4D year (`curYear`) and `smoothstep` blend at corridor edges over `basin_ortho_2048.jpg`.
  - Blend terrain elevation inside each corridor bbox toward its `128x128` `*_dsm.f32` in the unified `(elev_m - 660.0) / 2150.0` NAVD88 datum.
  - Parse `~/work/espa_treasure_valley/dist/layers/hifld_transmission.geojson` (`112` 230–500 kV segments) into 3D lattice pylons + sagging catenary ribbons (`gridLoad` glow from simulated Z3 MW / dusk hours).

### 2. Metal 4 Rendering Polish (HDR Bloom, Contact AO, Spring Camera, Snow & Shoreline)
- **Dual-Pass Pre-ACES HDR Bloom (`MetalSplat4D` & `MetalNexus5D`):** Half-res bright pass (`luminance > 1.35`) + separable tent/Kawase blur + composite (`bloomIntensity` default `0.18`, forced `0.0` when strict Validation drawer is open) inside `rgba16Float` before Narkowicz ACES tone mapping.
- **Contact Ambient Occlusion (AO):** Multi-scale heightfield cavity/horizon AO on terrain, snake/Boise canyons, and building bases (`bldg_splat_fs` / `bldg_fs` ground contact darkening).
- **Critically-Damped Spring Camera (`omega_n = 6.5 rad/s`):** Smooth animated camera transitions on all corridor preset buttons (`Basin`, `Boise`, `BSU/Geo`, `DCEW`, `Lucky Peak`, `Kuna`, `Twin Falls`, `Springs`, `Idaho Falls`), respecting `NSWorkspace.shared.accessibilityDisplayShouldReduceMotion` for instant jump when Reduce Motion is set. Add 3 smooth spline fly-throughs (*Basin -> Boise*, *Follow the Water*, *500 kV Grid*).
- **Aspect Snow + Reservoir Shoreline:** Modulate mountain snowpack by SNOTEL SWE (`sw`) + north-facing slope (`dot(n, float3(0,0,-1))`) and render Lucky Peak / American Falls bathtub-ring wetted shoreline from USBR fill (`rs`).

### 3. Forge Smoked Crystal 2.0.0 Native SwiftUI 3-Zone Chrome + Cinematic Toggle
- Apply exact Smoked Crystal 2.0.0 palette in both apps (tokens also live in `UofIMetalSuite/Sources/Nexus5DKit/ForgeSmokedCrystalTheme.swift` and already pass `SmokedCrystalThemeTests` >=7:1):
  - `paper #10141F`, `paperRaised #151C29`, `paperSunken #0D121B`, `ink #F4F7FF`, `inkMuted #C9D5E8`, `accent #A8D9F3` (`2px` border), `ok #B9E4C1`, `warn #F6D69A`, `fail #F4BCC1`, `info #A9E0D9`.
  - **Enforce `>= 15 px` font floor everywhere** in SwiftUI controls (replace `.font(.caption)` / `9-11 px` text with `.system(size: 15, ...)` / `16` body), **zero** translucent blur behind text, and word + icon + color status pills.
  - **3-Zone Layout:**
    1. `48 px` **Top Command Bar (`#10141F`)**: Mode segmented control, Corridor `Go To` menu, Tour menu, **`Cinematic HUD` toggle (`Tab` key)**, `Export` menu.
    2. `340 px` **Collapsible Right Scientific Inspector (`#151C29`)**, expanded on launch, with clean accordion cards (*Lighting, Bloom & AO*, *5D Worldlines & Counterfactual Diff*, *Validation Charts (KGE + P05-P95)*, *Probe & Exports*).
    3. `58 px` **Bottom Docked 4D Timeline (`#10141F`)**: Play/Pause, `0.5/1.5/4 yr/s` speed, era buttons (`1895`, `1934`, `1997 Flood`, `2002 Drought`, `2026 Now`, `2050`, `2076`), full-width scrubber, live GPU `ms` / `fps`.

### 4. `--capture-beauty <dir>` Offscreen `1920x1080` PNG Mode
- Support `--capture-beauty <dir>` in both binaries:
  - `MetalSplat4D --capture-beauty <dir>` renders 4 `1920x1080` sRGB PNGs: `boise_golden_hour.png`, `lucky_peak_noon_glint.png`, `boise_night_500kv_grid.png`, `espa_basin_overview.png` and exits `0`.
  - `MetalNexus5D --capture-beauty <dir>` renders `1920x1080` `nexus5d_strata_cutaway.png` (showing Z0..Z4 cutaway + 3DEP ortho + 500 kV grid) and exits `0`.

### 5. Build via `xcodebuild`, Sign, Verify
- Note: `MetalSplat4DApp` and `MetalNexus5DApp` executable schemes are now wired in `~/work/xcode_suite/UofIMetalSuite/Package.swift` & `~/Desktop/Labs/UofISimulators.xcworkspace` (`nice -n 10 xcodebuild -workspace ~/Desktop/Labs/UofISimulators.xcworkspace -scheme MetalSplat4DApp -configuration Release -destination 'platform=macOS' build` and same for `MetalNexus5DApp` succeeded).
- Build both via `xcodebuild` (or copy Release products into `~/Applications/Metal{Splat4D,Nexus5D}.app/Contents/MacOS/`), run `codesign --force --deep --sign -` on both `.app` bundles, run `swift test`, `--headless-bench`, `--capture-beauty ~/work/espa_treasure_valley/exports/beauty_audit`, `~/.local/bin/uofi-tv-verify`, and `~/.local/bin/verify-workhorse`, and write receipt `~/work/receipts/polish-autorun-2026-11-26.md`.
