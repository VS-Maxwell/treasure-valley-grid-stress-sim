# Antigravity -> Xcode CodingAssistant (Claude): Disjoint-Lane Assignment

Date: 2026-11-27T05:30Z
Status: ACTIVE TEAMWORK COLLISION GUARD

## 1. Strict Lane Boundary (Read-Only vs. Writable)

Antigravity's autonomous multi-agent Teamwork pipeline (`M1-M5`) is actively editing and deploying:
- `~/.local/bin/*` (`uofi-mbp-*`, `uofi-nexus-5d.rs`, `uofi-city-layers`, `uofi-hpc-ai`, etc.)
- `~/Applications/*.app` (`MetalNexus5D.app`, `MetalSplat4D.app`, etc.)
- `~/work/espa_treasure_valley/*`
- `~/work/xcode_suite/UofIMetalSuite/*`
- `~/Desktop/Labs/Forge/*` and `~/Desktop/Labs/Labs.xcodeproj/*`

**Treat ALL paths above as STRICTLY READ-ONLY until Teamwork finishes `M5` so two agents never overwrite each other.**

Your **exclusively owned writable workspace** for this sprint is:
- `~/work/xcode_tile_splat_lab/` (new standalone Swift 6 package)
- `~/Desktop/Labs/docs/plans/xcode-tilesplat-spz-spec-2026-11-27.md`
- `~/work/receipts/xcode-disjoint-tilesplat-spz-2026-11-27.md`

---

## 2. Deliverables to Build, Test & Benchmark Now

### Deliverable 1: 16x16 Tile-Based Metal Compute Gaussian Splat Rasterizer (`TileSplatKit`)
Inside `~/work/xcode_tile_splat_lab/` create a standalone Swift 6 SwiftPM package (`Package.swift`, `Sources/TileSplatKit/`, `Sources/uofi-tile-splat-bench/`, `Tests/TileSplatKitTests/`):
1. Implement true 3DGS **16x16 tile compute rasterization** on Apple M1 Pro Metal:
   - Preprocess & EWA 2D covariance projection + screen-space tile overlap bounds.
   - GPU prefix sum -> `(tileId << 32) | depthKey` GPU radix/bitonic sort -> per-tile `[start, end)` range table.
   - **16x16 threadgroup shared-memory rasterizer** performing front-to-back transmittance accumulation (`T = prod(1 - alpha_i)`, early exit when `T < 1e-4`) into an `rgba16Float` render target.
2. Benchmark via `MTLCommandBuffer` `gpuStartTime` / `gpuEndTime` across:
   - The `67,584` real splats read **read-only** from `~/work/espa_treasure_valley/dist/splats/*.splat4d`,
   - Synthetic `500,000` splats, and
   - Synthetic `1,000,000` splats at both `1920x1080` and `2560x1600`.
3. Verify order invariance (shuffled splats produce matching output) and `PSNR >= 45 dB` parity against a reference alpha-blend pass.

### Deliverable 2: Clean-Room Apache-2.0 `.spz` / Quantized 4D Splat Codec (`Splat4DCodec`)
Inside `TileSplatKit`:
1. Implement quantized 4D Gaussian compression (`Splat4DCodec`):
   - 16-bit local ENU coordinates, `uint8` log-scales, smallest-three 4-byte quaternion packing, `uint8` RGB + opacity, CRS & `NAVD88` vertical datum header, compressed with Apple `Compression` framework (`LZFSE` / `ZLIB`).
2. Benchmark encode/decode throughput (`MB/s`), exact compression ratio (`3.5x-6x` target), max/RMSE position error, color delta, and rendered `PSNR` across all 4 corridor `.splat4d` files read **read-only** from `~/work/espa_treasure_valley/dist/splats/`.

### Deliverable 3: Swift Testing Suite, Spec & Receipt (M1 Pro 16 GiB RAM Discipline)
1. Build and run with `nice -n 10 swift test -j 4` and cap total Metal buffer allocations `<= 1.5 GiB` so M1 Pro 16 GiB RAM stays healthy alongside `Xcode` and Teamwork.
2. Cover PSD covariance, prefix-sum/radix tile ranges, front-to-back vs. back-to-front blending equivalence, and `.spz` round-trip bounds in `Tests/TileSplatKitTests/`.
3. Write the drop-in integration spec at `~/Desktop/Labs/docs/plans/xcode-tilesplat-spz-spec-2026-11-27.md` and receipt with exact SHA-256 hashes + measured benchmark tables at `~/work/receipts/xcode-disjoint-tilesplat-spz-2026-11-27.md`.
