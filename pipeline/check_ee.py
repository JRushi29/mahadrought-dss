"""Step 0 check: authenticate to Earth Engine and compute Solapur's area.

Passes when the area is within the configured tolerance of the census value.
"""
import sys
from pathlib import Path

import ee
import yaml

from ee_auth import init_ee

cfg = yaml.safe_load((Path(__file__).parent / "config.yaml").read_text())["area"]

init_ee()

districts = ee.FeatureCollection(cfg["boundary_asset"]).filter(
    ee.Filter.eq("ADM1_NAME", cfg["state"])
)
match = districts.filter(ee.Filter.eq("ADM2_NAME", cfg["district"]))

if match.size().getInfo() != 1:
    names = sorted(districts.aggregate_array("ADM2_NAME").getInfo())
    sys.exit(f"Expected one '{cfg['district']}' boundary; districts found: {names}")

area_km2 = match.geometry().area(maxError=100).divide(1e6).getInfo()
expected = cfg["expected_area_km2"]
error = abs(area_km2 - expected) / expected

print(f"Earth Engine OK. {cfg['district']} area: {area_km2:,.0f} km2 "
      f"(census {expected:,} km2, difference {error:.1%})")

if error > cfg["area_tolerance"]:
    sys.exit(f"Area differs from census by more than {cfg['area_tolerance']:.0%}")
