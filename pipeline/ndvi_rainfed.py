"""Step 4 input: NDVI over rainfed cropland per unit and 8-day period (vegetation group of the indicators).

Same NDVI as the baseline (MOD13Q1 + MYD13Q1, SummaryQA <= 1, composites starting up to 8 days before the
period) but masked to rainfed cropland (rainfed_mask.py). One request per year (46 bands).
Units with no rainfed cropland get no value; indicators.py then falls back to all-cropland NDVI and says so.

Usage: python ndvi_rainfed.py --first 2001 --last 2026 --units villages.parquet --simplify 0.0002 --out ndvi_rainfed.parquet
"""
import argparse

import ee
import geopandas as gpd
import pandas as pd

from baseline import CRS, SCALE, compute, periods, to_ee
from ee_auth import init_ee
from rainfed_mask import rainfed_mask


def year_image(year, mask):
    col = ee.ImageCollection("MODIS/061/MOD13Q1").merge(ee.ImageCollection("MODIS/061/MYD13Q1"))

    def qa(img):
        return img.select("NDVI").multiply(0.0001).updateMask(img.select("SummaryQA").lte(1))
    bands = []
    for i, (s, e) in enumerate(periods(year)):
        s, e = ee.Date(str(s)), ee.Date(str(e))
        c = col.filterDate(s.advance(-8, "day"), e)
        img = ee.Image(ee.Algorithms.If(c.size().gt(0), c.map(qa).mean(), ee.Image.constant(0).updateMask(0)))
        bands.append(ee.Image(img).updateMask(mask).rename(f"p{i:02d}"))
    return ee.Image.cat(bands)


def run(units, year, tol, mask):
    fc = to_ee(units, tol)
    table = year_image(year, mask).reduceRegions(fc, ee.Reducer.mean(), SCALE, CRS).map(lambda f: f.setGeometry(None))
    wide = compute(table).drop(columns=["geo"], errors="ignore")
    long = wide.melt(id_vars="unit_id", var_name="p", value_name="ndvi_rainfed")
    starts = {f"p{i:02d}": str(s) for i, (s, _) in enumerate(periods(year))}
    long["period_start"] = long.p.map(starts)
    return long[["unit_id", "period_start", "ndvi_rainfed"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", type=int, required=True)
    ap.add_argument("--last", type=int, required=True)
    ap.add_argument("--units", default="villages.parquet")
    ap.add_argument("--simplify", type=float, default=0.0002)
    ap.add_argument("--out", default="ndvi_rainfed.parquet")
    a = ap.parse_args()

    init_ee()
    units = gpd.read_parquet(a.units)
    mask = rainfed_mask()
    out = []
    for y in range(a.first, a.last + 1):
        out.append(run(units, y, a.simplify, mask))
        print(f"{y}: {out[-1].ndvi_rainfed.notna().sum()} values, {out[-1].unit_id.nunique()} units")
    pd.concat(out, ignore_index=True).to_parquet(a.out)


if __name__ == "__main__":
    main()
