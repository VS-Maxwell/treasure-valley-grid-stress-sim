#!/usr/bin/env node
// SPDX-License-Identifier: Apache-2.0 OR MIT
// Pack the Snake River network (USGS NLDI / NHDPlusV2 flowlines) and USGS NWIS
// annual-mean streamflow into one human-editable JSON file for the cockpit.
//
//   node tools/pack_snake_river.mjs            # rebuild from data/raw/...
//
// To refresh the raw inputs, see the URLs in RIVERS / STATS_URL / SITES_URL below
// (plain curl works; no key is needed).
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const RAW_DIR = join(ROOT, "data/raw/usgs-snake-river-20261203");
const OUTPUT = join(ROOT, "app/public/data/usgs-snake-river-network-v1.json");
const RECEIPT = join(ROOT, "receipts/usgs-snake-river-20261203.json");
const RETRIEVED_AT = "2026-12-03T10:33:00Z";
const BOUNDS = { west: -119, east: -111, south: 42, north: 46 };
const SIMPLIFY_DEGREES = 0.0015; // about 150 m; raise for a lighter file
const NLDI = "https://api.water.usgs.gov/nldi/linked-data";
const GAUGES =
  "13037500,13069500,13088000,13154500,13172500,13269000,13290450,13213000";
const STATS_URL = `https://waterservices.usgs.gov/nwis/stat/?format=rdb&sites=${GAUGES}&statReportType=annual&statTypeCd=mean&parameterCd=00060`;
const SITES_URL = `https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=${GAUGES}&siteOutput=expanded`;

const RIVERS = [
  {
    id: "snake",
    name: "Snake River",
    role: "mainstem",
    files: ["snake_um.json", "snake_dm.json"],
    urls: [
      `${NLDI}/comid/24193082/navigation/UM/flowlines?f=json&distance=1500`,
      `${NLDI}/comid/24193082/navigation/DM/flowlines?f=json&distance=320`,
    ],
    note: "NHDPlusV2 main path upstream and downstream of USGS 13269000 (Snake River at Weiser), clipped to the scene.",
  },
  {
    id: "boise",
    name: "Boise River",
    role: "tributary",
    files: ["boise_um.json"],
    urls: [
      `${NLDI}/nwissite/USGS-13213000/navigation/UM/flowlines?f=json&distance=400`,
    ],
    note: "NHDPlusV2 upstream-main path from USGS 13213000 (Boise River near Parma).",
  },
  {
    id: "payette",
    name: "Payette River",
    role: "tributary",
    files: ["payette_um.json"],
    urls: [
      `${NLDI}/nwissite/USGS-13251000/navigation/UM/flowlines?f=json&distance=400`,
    ],
    note: "NHDPlusV2 upstream-main path from USGS 13251000 (Payette River near Payette).",
  },
  {
    id: "owyhee",
    name: "Owyhee River",
    role: "tributary",
    files: ["owyhee_um.json"],
    urls: [
      `${NLDI}/nwissite/USGS-13183000/navigation/UM/flowlines?f=json&distance=500`,
    ],
    note: "NHDPlusV2 upstream-main path from USGS 13183000 (Owyhee River below Owyhee Dam), clipped at 42N.",
  },
  {
    id: "henrys-fork",
    name: "Henrys Fork",
    role: "tributary",
    files: ["henrys_um.json"],
    urls: [
      `${NLDI}/nwissite/USGS-13056500/navigation/UM/flowlines?f=json&distance=300`,
    ],
    note: "NHDPlusV2 upstream-main path from USGS 13056500 (Henrys Fork near Rexburg).",
  },
];

const GAUGE_RIVER = { 13213000: "boise" };

function sha256(path) {
  return createHash("sha256").update(readFileSync(path)).digest("hex");
}
const key = (c) => `${c[0].toFixed(6)},${c[1].toFixed(6)}`;
const round = (value) => Math.round(value * 1e5) / 1e5;

function chain(features) {
  const byStart = new Map();
  const ends = new Set();
  for (const feature of features) {
    const coords = feature.geometry.coordinates;
    if (feature.geometry.type !== "LineString" || coords.length < 2) continue;
    byStart.set(key(coords[0]), coords);
    ends.add(key(coords.at(-1)));
  }
  const lines = [];
  const used = new Set();
  const heads = [...byStart.keys()].filter((start) => !ends.has(start));
  for (const head of [...heads, ...byStart.keys()]) {
    if (used.has(head)) continue;
    const line = [];
    let cursor = head;
    while (byStart.has(cursor) && !used.has(cursor)) {
      used.add(cursor);
      const coords = byStart.get(cursor);
      line.push(...(line.length ? coords.slice(1) : coords));
      cursor = key(coords.at(-1));
    }
    if (line.length > 1) lines.push(line);
  }
  return lines;
}

function simplify(points, tolerance) {
  if (points.length < 3) return points;
  const keep = new Uint8Array(points.length);
  keep[0] = keep[points.length - 1] = 1;
  const stack = [[0, points.length - 1]];
  while (stack.length) {
    const [first, last] = stack.pop();
    const [ax, ay] = points[first];
    const [bx, by] = points[last];
    const dx = bx - ax;
    const dy = by - ay;
    const length = Math.hypot(dx, dy) || 1e-12;
    let worst = -1;
    let distance = tolerance;
    for (let index = first + 1; index < last; index += 1) {
      const [px, py] = points[index];
      const d = Math.abs(dy * (px - ax) - dx * (py - ay)) / length;
      if (d > distance) {
        distance = d;
        worst = index;
      }
    }
    if (worst > 0) {
      keep[worst] = 1;
      stack.push([first, worst], [worst, last]);
    }
  }
  return points.filter((_, index) => keep[index]);
}

function clip(line) {
  const parts = [];
  let current = [];
  for (const point of line) {
    const inside =
      point[0] >= BOUNDS.west &&
      point[0] <= BOUNDS.east &&
      point[1] >= BOUNDS.south &&
      point[1] <= BOUNDS.north;
    if (inside) current.push(point);
    else if (current.length) {
      if (current.length > 1) parts.push(current);
      current = [];
    }
  }
  if (current.length > 1) parts.push(current);
  return parts;
}

function rdbRows(path) {
  const lines = readFileSync(path, "utf8")
    .split(/\r?\n/u)
    .filter((line) => line && !line.startsWith("#"));
  const header = lines[0].split("\t");
  return lines.slice(2).map((line) => {
    const cells = line.split("\t");
    return Object.fromEntries(
      header.map((name, index) => [name, cells[index] ?? ""]),
    );
  });
}

const sources = [];
const rivers = RIVERS.map((river) => {
  const features = river.files.flatMap((file, index) => {
    const path = join(RAW_DIR, file);
    sources.push({
      file,
      url: river.urls[index],
      bytes: statSync(path).size,
      sha256: sha256(path),
    });
    return JSON.parse(readFileSync(path, "utf8")).features;
  });
  const lines = chain(features)
    .flatMap(clip)
    .map((line) =>
      simplify(line, SIMPLIFY_DEGREES).map(([lon, lat]) => [
        round(lon),
        round(lat),
      ]),
    )
    .filter((line) => line.length > 1)
    .sort((a, b) => b.length - a.length);
  return {
    id: river.id,
    name: river.name,
    role: river.role,
    source_flowline_count: features.length,
    vertex_count: lines.reduce((sum, line) => sum + line.length, 0),
    note: river.note,
    lines,
  };
});

for (const [file, url] of [
  ["stats.rdb", STATS_URL],
  ["sites.rdb", SITES_URL],
]) {
  const path = join(RAW_DIR, file);
  sources.push({ file, url, bytes: statSync(path).size, sha256: sha256(path) });
}
const stats = rdbRows(join(RAW_DIR, "stats.rdb"));
const gauges = rdbRows(join(RAW_DIR, "sites.rdb"))
  .map((site) => {
    const annual = {};
    for (const row of stats)
      if (
        row.site_no === site.site_no &&
        row.parameter_cd === "00060" &&
        row.mean_va !== ""
      )
        annual[row.year_nu] = Number(row.mean_va);
    const values = Object.values(annual);
    const years = Object.keys(annual).map(Number);
    return {
      site_no: site.site_no,
      name: site.station_nm.replace(/\s+/gu, " ").trim(),
      river: GAUGE_RIVER[site.site_no] ?? "snake",
      longitude: round(Number(site.dec_long_va)),
      latitude: round(Number(site.dec_lat_va)),
      drainage_area_square_miles: Number(site.drain_area_va),
      first_year: Math.min(...years),
      last_year: Math.max(...years),
      year_count: years.length,
      period_mean_cfs: Math.round(
        values.reduce((sum, value) => sum + value, 0) / values.length,
      ),
      annual_mean_cfs: annual,
    };
  })
  .sort((a, b) => b.longitude - a.longitude);

const pack = {
  schema_version: 1,
  id: "usgs-snake-river-network-v1",
  truth_state: "observed",
  providers: [
    "U.S. Geological Survey Network Linked Data Index (NHDPlusV2 flowlines)",
    "U.S. Geological Survey National Water Information System (annual statistics)",
  ],
  retrieved_at: RETRIEVED_AT,
  source_receipt: "receipts/usgs-snake-river-20261203.json",
  bounds_wgs84: BOUNDS,
  flow_statistic:
    "calendar-year mean of daily discharge, USGS parameter 00060, cubic feet per second",
  simplification_degrees: SIMPLIFY_DEGREES,
  how_to_edit: [
    "Each river has 'lines': lists of [longitude, latitude] points. Add, remove or reshape rivers here and reload the page.",
    "Each gauge has 'annual_mean_cfs': {year: flow}. Add years or gauges and the bars and readouts follow.",
    "Values you type yourself are no longer USGS observations: change 'truth_state' to 'synthetic' if you do.",
  ],
  limitations: [
    "River lines are simplified NHDPlusV2 main paths for display; they are not a hydraulic model and widths are not to scale.",
    "Annual means are regulated flows as measured (dams and diversions included), not natural flow.",
    "Recent years can include provisional USGS data.",
    "No river routing, water-rights accounting or reservoir operation is simulated.",
  ],
  rivers,
  gauges,
};
writeFileSync(OUTPUT, `${JSON.stringify(pack)}\n`);
const receipt = {
  schema_version: 1,
  id: "usgs-snake-river-sources-v1",
  created_at: RETRIEVED_AT,
  retrieval_note:
    "Fetched with curl from the public USGS services listed per object; no credential used.",
  objects: sources,
  packed_output: {
    path: "app/public/data/usgs-snake-river-network-v1.json",
    bytes: statSync(OUTPUT).size,
    sha256: sha256(OUTPUT),
  },
};
writeFileSync(RECEIPT, `${JSON.stringify(receipt, null, 2)}\n`);
console.log(
  rivers
    .map(
      (river) =>
        `${river.name}: ${river.lines.length} lines, ${river.vertex_count} vertices`,
    )
    .join("\n"),
);
console.log(
  gauges
    .map(
      (g) =>
        `${g.site_no} ${g.name} ${g.first_year}-${g.last_year} n=${g.year_count} mean=${g.period_mean_cfs}`,
    )
    .join("\n"),
);
console.log(`packed ${statSync(OUTPUT).size} bytes`);
