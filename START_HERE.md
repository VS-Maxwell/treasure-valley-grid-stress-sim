# Start here: your editable Treasure Valley + Snake River model

This folder is the complete Treasure Valley Earth-State Simulator: all source code,
all data packs, and a ready-built copy. It now includes the Snake River.

## Run it

**Easiest:** double-click `Start Model.command`. It opens the model in your browser.
The first run installs the build tools (about a minute, needs internet once).
If macOS blocks it, right-click the file, choose Open, then Open again.

**By hand** (Node.js 22.12 or newer):

```bash
npm install
npm run dev        # live model at http://localhost:5173 (edits to code reload instantly)
```

Close the Terminal window to stop it.

## Change things without touching code

Edit the file, save, reload the browser page. No rebuild.

| I want to change | Edit this file |
|---|---|
| Starting scene and year, play speed, terrain height, camera, which layers show, river colours and widths, panel text | `app/public/config/model-settings.json` |
| The Snake River and tributary lines, gauge locations, yearly flows | `app/public/data/usgs-snake-river-network-v1.json` |

`model-settings.json` cannot break the model: a wrong value is ignored and the built-in
default is used. The river file is checked for shape only; if it is malformed the river
layer switches off and the Evidence drawer says why.

If you type your own flows or draw your own river, set `"truth_state": "synthetic"` in the
river file. The Evidence drawer then labels the layer as hand-edited instead of USGS observed.

## Change the model itself (code)

With `npm run dev` running, save a file and the browser updates.

| I want to change | File |
|---|---|
| Scene titles, descriptions, metrics | `app/src/simulation/sceneContent.ts` |
| What Stress / Follow / Explore do, timeline rules | `app/src/simulation/SimulationStore.ts` |
| Truth-state rules (observed / modeled / blocked) | `app/src/contracts.ts` |
| How anything is drawn in 3D (terrain, aquifers, grid, dams, river) | `app/src/render/ThreeCockpitRenderer.ts` |
| Side panel, evidence drawer, charts | `app/src/ui/HudController.ts` |
| Page layout and styling | `app/index.html`, `app/src/styles.css` |
| Setting names, defaults and limits | `app/src/settings.ts` |
| Grid branch loadings for the seven energy scenarios | `app/public/data/grid-screening-model-v2.json` |

Check your changes: `npx vitest run --config vite.config.ts` (unit tests) and
`npm run build` (strict type check plus a fresh `dist/`).

## What the Snake River layer is, and is not

- **River lines:** USGS NLDI / NHDPlusV2 main-path flowlines for the Snake River (Wyoming line to
  46°N), Boise, Payette, Owyhee and Henrys Fork, simplified to about 150 m. Truth state: observed.
- **Gauge bars:** USGS NWIS calendar-year mean discharge at eight gauges (Heise, Blackfoot, Milner,
  King Hill, Murphy, Weiser, Hells Canyon Dam, Boise near Parma), 1910-2025 depending on the gauge.
  Move the timeline and the bars follow. A grey bar means no record for that year (the period mean is shown).
- **Not modelled:** river routing, reservoir operation, diversions, water rights, forecasts.
  Flows are regulated flows as measured. Ribbon width is a display size, not river width.
- Retrieved 2026-12-03. Sources and SHA-256 hashes: `receipts/usgs-snake-river-20261203.json`.
  Rebuild the pack from the raw downloads with `node tools/pack_snake_river.mjs`.

Everything else keeps the boundaries in `README.md`: no screen is a validated forecast,
and the truth-state labels stay on.

## Before sharing this folder

`RELEASE_STATUS.json` still lists open gates (grid source terms, IDWR ESPAM redistribution terms).
The public website carries only the reviewed six-file preview. This full folder is your working copy.
