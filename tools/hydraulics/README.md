# Snake River at Weiser routing example

This optional physical layer uses seven approved USGS daily mean discharges at the Snake River at Weiser, Idaho (USGS-13269000, June 1–7, 2024) as boundary inflow to a hypothetical downstream reach. The input is measured at Weiser. Every downstream flow and storage number in the CSV is an illustrative model result. The model has no surveyed downstream endpoint or calibration target.

The linear reservoir equations are `dS/dt = I − Q` and `S = K Q`. Flow is in m³/s, storage in m³ and time in seconds. Each daily mean inflow is held constant for 86,400 seconds. Initial outflow equals first-day inflow. A fixed 18-hour storage coefficient illustrates attenuation. There are no tributaries, diversions, reservoir operations, lateral exchanges, or channel geometry. For each day the model evaluates the exact exponential solution and integrates outflow over the interval. It checks inflow volume less outflow volume against the change in storage, with a 0.00001 m³ closure tolerance. Numerical closure verifies the implementation. Physical validation requires observed downstream discharge and independent-period calibration testing.

Run from the repository root with Python 3.9 or later.

```sh
python3 tools/hydraulics/route_weiser.py
python3 -m unittest discover -s tools/hydraulics
```

The script recreates the daily CSV and summary from the original GeoJSON snapshot. The receipt records its SHA-256 and upstream URL. For a scene, a chart may overlay observed inflow at Weiser and modeled downstream daily mean outflow. Use the dates as discrete daily means and display the source and truth state alongside the chart. Stage or flood-depth rendering requires additional hydraulic data.

[USGS station metadata](https://api.waterdata.usgs.gov/ogcapi/v0/collections/monitoring-locations/items/USGS-13269000?f=json)
