# Forge of Assay visualization plans

Review date: 2026-11-26. Reviewer: Claude (Forge IV&V), from a read-only pass over
the sources below plus spot checks of every claim that drives a recommendation.

| Plan | Covers | Sources reviewed |
|---|---|---|
| [MetalSplat4D: photorealistic 4D splats](metalsplat4d-photoreal-4d-plan.md) | Gaussian-splat scenes of Boise, Kuna/Micron, Lucky Peak, Thousand Springs | `~/.local/bin/uofi-mbp-metal-splat4d.swift`, `uofi-mbp-gsplat-esri.py`, `uofi-mbp-video-splat.swift`, `~/work/gsplat_esri_sim/` |
| [MetalNexus5D: a model scientists can use](metalnexus5d-science-plan.md) | ESPA / Treasure Valley water-energy "5D" cube and its renderer | `~/.local/bin/uofi-nexus-5d.rs`, `uofi-mbp-metal-nexus5d.swift`, `uofi-mbp-metal-espa.swift`, `~/work/espa_treasure_valley/` |

## One-paragraph summary

Both apps are polished demos, not yet measurement tools. The splat scenes are not
trained Gaussian splats: every splat is placed by rules from a coarse DEM and one
imagery pixel, drawn without depth sorting, with a chaos warp switched on by default.
The Nexus cube is a set of dimensionless indices on an 8 km grid with hand-placed
sources, not a groundwater model, and its forecasts replay 1895–1945 hydrology.
Its station water balance *is* calibrated against real USGS/NRCS/USBR/EIA data, but
holdout skill is weak (groundwater head KGE 0.03). The good news is that the data
needed to fix both already sits unused in `~/work/espa_treasure_valley/dist/`
(4 m corridor orthos and DSMs for four epochs, IDWR ESPAM 2.2 layers, COMPASS
growth layers), and public-domain lidar and imagery cover the whole Treasure Valley.

## Priorities across both plans

1. **Truth in labeling** (days). Turn off the chaos warp, label indices as indices,
   show model output by default, record a CRS and metres everywhere.
2. **Real geometry and imagery** (weeks). Build the scenes from USGS 3DEP lidar +
   NAIP (public domain) and the existing 4 m epochs; train real Gaussian splats on
   the HSC A6000s with Apache-2.0 `gsplat`.
3. **Real physics and uncertainty** (months). Couple to IDWR's ESPAM 2.2 / Treasure
   Valley MODFLOW models, add an ensemble, and validate against wells and gauges.
4. **Photorealism** (in parallel). Depth sort, spherical harmonics, physically based
   sun and sky from real date/time, HDR tone mapping, shadows, water reflections.

Each plan ends with acceptance criteria so progress can be checked, not argued.

**Status 2026-11-26:** Phase 0 of both plans is deployed and verified on the workstation
(`verify-workhorse` all gates, `uofi-tv-verify` OK). See the Status section at the end of each plan.
