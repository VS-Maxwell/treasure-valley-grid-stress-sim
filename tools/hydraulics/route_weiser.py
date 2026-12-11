"""Route a checked snapshot of USGS daily mean discharge through one linear store."""
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "usgs-weiser-daily.geojson"
QUERY = ("https://api.waterdata.usgs.gov/ogcapi/v0/collections/daily/items?f=json"
         "&monitoring_location_id=USGS-13269000&parameter_code=00060"
         "&statistic_id=00003&time=2024-06-01/2024-06-07&limit=100")
CFS_TO_CMS = 0.3048 ** 3
DAY = 86400.0


def read_inflows(payload):
    features = json.loads(payload)["features"]
    expected = {"monitoring_location_id": "USGS-13269000", "parameter_code": "00060",
                "statistic_id": "00003", "unit_of_measure": "ft^3/s",
                "approval_status": "Approved", "qualifier": None}
    rows = []
    for feature in features:
        p = feature["properties"]
        if any(p.get(field) != value for field, value in expected.items()):
            raise ValueError("Station, statistic, unit, qualifier or approval mismatch")
        q = float(p["value"])
        if not math.isfinite(q) or q < 0:
            raise ValueError("Invalid inflow")
        rows.append((dt.date.fromisoformat(p["time"]), q))
    rows.sort()
    expected_dates = [dt.date(2024, 6, 1) + dt.timedelta(days=i) for i in range(7)]
    if [d for d, _ in rows] != expected_dates:
        raise ValueError("Expected one record per day for June 1–7")
    return rows


def step(inflow, starting_discharge, seconds, storage_seconds):
    """Return end discharge, integrated outflow, and signed continuity residual."""
    if not all(math.isfinite(v) for v in (inflow, starting_discharge, seconds, storage_seconds)):
        raise ValueError("Nonfinite flow or time")
    if min(inflow, starting_discharge) < 0 or min(seconds, storage_seconds) <= 0:
        raise ValueError("Flows must be nonnegative and durations positive")
    released = -math.expm1(-seconds / storage_seconds)
    end = starting_discharge + (inflow - starting_discharge) * released
    out_volume = inflow * seconds + (starting_discharge - inflow) * storage_seconds * released
    residual = inflow * seconds - out_volume - storage_seconds * (end - starting_discharge)
    return end, out_volume, residual


def main():
    raw = SOURCE.read_bytes()
    inputs = read_inflows(raw)
    k = 18 * 3600
    flow = inputs[0][1] * CFS_TO_CMS
    start_store = k * flow
    output = []
    for date, cfs in inputs:
        inflow = cfs * CFS_TO_CMS
        flow, release, residual = step(inflow, flow, DAY, k)
        output.append(dict(date=date.isoformat(), observed_inflow_cfs=cfs,
                           observed_inflow_m3_s=inflow, modeled_mean_outflow_m3_s=release / DAY,
                           modeled_end_outflow_m3_s=flow, modeled_end_storage_m3=k * flow,
                           inflow_volume_m3=inflow * DAY, outflow_volume_m3=release,
                           continuity_residual_m3=residual))
    total_in = math.fsum(r["inflow_volume_m3"] for r in output)
    total_out = math.fsum(r["outflow_volume_m3"] for r in output)
    delta = flow * k - start_store
    residual = total_in - total_out - delta
    if max(abs(residual), *(abs(r["continuity_residual_m3"]) for r in output)) > 1e-5:
        raise ValueError("Continuity tolerance exceeded")
    with (ROOT / "weiser-routing.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    receipt = dict(source_url=QUERY, station="Snake River at Weiser, Idaho",
                   input_sha256=hashlib.sha256(raw).hexdigest(),
                   source_response_timestamp=json.loads(raw)["timeStamp"], approved_daily_means=len(inputs),
                   input_units="ft^3/s", conversion_m3_per_ft3=CFS_TO_CMS,
                   truth_state="illustrative uncalibrated modeled outflow downstream of observed inflow",
                   storage_coefficient_h=k / 3600, initial_storage_m3=start_store,
                   total_inflow_m3=total_in, total_outflow_m3=total_out,
                   storage_change_m3=delta, continuity_residual_m3=residual,
                   max_abs_daily_residual_m3=max(abs(r["continuity_residual_m3"]) for r in output),
                   peak_observed_inflow_m3_s=max(r["observed_inflow_m3_s"] for r in output),
                   peak_modeled_daily_mean_outflow_m3_s=max(r["modeled_mean_outflow_m3_s"] for r in output))
    (ROOT / "routing-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
