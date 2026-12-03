import type { GeoBounds } from "./geo";
import type { Position } from "./gridTypes";

export interface SnakeRiverLine {
  readonly id: string;
  readonly name: string;
  readonly role: "mainstem" | "tributary";
  readonly note?: string;
  readonly lines: readonly (readonly Position[])[];
}

export interface SnakeRiverGauge {
  readonly site_no: string;
  readonly name: string;
  readonly river: string;
  readonly longitude: number;
  readonly latitude: number;
  readonly drainage_area_square_miles?: number;
  readonly period_mean_cfs: number;
  readonly annual_mean_cfs: Readonly<Record<string, number>>;
}

export interface SnakeRiverNetwork {
  readonly schema_version: 1;
  readonly id: string;
  /** "observed" for the shipped USGS pack; set "synthetic" if you hand-edit values. */
  readonly truth_state: "observed" | "synthetic";
  readonly retrieved_at?: string;
  readonly bounds_wgs84?: GeoBounds;
  readonly flow_statistic?: string;
  readonly rivers: readonly SnakeRiverLine[];
  readonly gauges: readonly SnakeRiverGauge[];
}

export interface GaugeFlow {
  readonly cfs: number;
  /** True only when the pack holds a value for exactly this year. */
  readonly forYear: boolean;
}

function isPosition(candidate: unknown): candidate is Position {
  return (
    Array.isArray(candidate) &&
    candidate.length >= 2 &&
    Number.isFinite(candidate[0]) &&
    Number.isFinite(candidate[1]) &&
    Math.abs(candidate[0] as number) <= 180 &&
    Math.abs(candidate[1] as number) <= 90
  );
}

/**
 * Deliberately tolerant: this file is meant to be edited by hand, so it checks
 * shape and numeric sanity rather than pinning counts or hashes.
 */
export function validateSnakeRiver(candidate: unknown): SnakeRiverNetwork {
  if (!candidate || typeof candidate !== "object")
    throw new Error("Snake River pack is not an object");
  const pack = candidate as Partial<SnakeRiverNetwork>;
  if (pack.schema_version !== 1)
    throw new Error("Snake River pack schema_version must be 1");
  if (pack.truth_state !== "observed" && pack.truth_state !== "synthetic")
    throw new Error("Snake River truth_state must be observed or synthetic");
  if (!Array.isArray(pack.rivers) || !Array.isArray(pack.gauges))
    throw new Error("Snake River pack needs rivers and gauges lists");
  pack.rivers.forEach((river, index) => {
    if (
      !river ||
      typeof river.name !== "string" ||
      (river.role !== "mainstem" && river.role !== "tributary") ||
      !Array.isArray(river.lines) ||
      !river.lines.every(
        (line: unknown) =>
          Array.isArray(line) && line.length > 1 && line.every(isPosition),
      )
    )
      throw new Error(`Snake River pack: river ${index + 1} is invalid`);
  });
  pack.gauges.forEach((gauge, index) => {
    if (
      !gauge ||
      typeof gauge.name !== "string" ||
      !isPosition([gauge.longitude, gauge.latitude]) ||
      !Number.isFinite(gauge.period_mean_cfs) ||
      !gauge.annual_mean_cfs ||
      typeof gauge.annual_mean_cfs !== "object" ||
      !Object.values(gauge.annual_mean_cfs).every(
        (value: unknown) =>
          typeof value === "number" && Number.isFinite(value) && value >= 0,
      )
    )
      throw new Error(`Snake River pack: gauge ${index + 1} is invalid`);
  });
  return pack as SnakeRiverNetwork;
}

/** Flow for a timeline year; falls back to the period mean when no record exists. */
export function gaugeFlow(gauge: SnakeRiverGauge, year: number): GaugeFlow {
  const value = gauge.annual_mean_cfs[String(Math.round(year))];
  return value === undefined
    ? { cfs: gauge.period_mean_cfs, forYear: false }
    : { cfs: value, forYear: true };
}

export function snakeRiverVertexCount(network: SnakeRiverNetwork): number {
  return network.rivers.reduce(
    (total, river) =>
      total + river.lines.reduce((sum, line) => sum + line.length, 0),
    0,
  );
}
