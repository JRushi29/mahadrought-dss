"""Step 3: per-village 8-day history from Earth Engine.

Usage: python baseline.py --year 2024 [--taluka 4248] [--villages villages.parquet] [--out out.parquet]

8-day periods follow the MODIS calendar: each year, periods start on day 1, 9, 17, ... 361
(the last one runs to 31 Dec). For each village and period the script returns:

  rain_mm       CHIRPS v3 (ERA5-partitioned, DAILY_RNL) total rainfall
  ndvi_crop     MODIS Terra+Aqua NDVI, mean over cropland pixels (ESA WorldCover class 40), good-quality only
  lst_c         MODIS daytime land surface temperature, deg C, good-quality only
  et_mm, pet_mm MODIS gap-filled ET and PET for the 8-day composite (released yearly)
  et8_mm, pet8_mm MODIS 8-day ET and PET (MOD16A2, from 2021, a few weeks behind) for the current season
  sm_surface, sm_rootzone  SMAP L4 soil moisture (m3/m3), from 31 Mar 2015
  t2m_c         ERA5-Land mean 2 m air temperature
  pev_mm        ERA5-Land potential evaporation total (positive mm)

Village values are area-weighted means at 250 m (coarse grids are sampled at 250 m,
so a village gets the share of each coarse pixel it covers).
"""
import argparse
import time
from datetime import date, timedelta

import ee
import geopandas as gpd
import pandas as pd

from ee_auth import init_ee

SCALE = 250
CRS = "EPSG:32643"  # fixed grid so every dataset and every check samples the same 250 m pixels


def periods(year):
    starts = [date(year, 1, 1) + timedelta(days=8 * i) for i in range(46)]
    ends = starts[1:] + [date(year + 1, 1, 1)]
    return list(zip(starts, ends))


def masked(names):
    return ee.Image.constant([0] * len(names)).rename(names).updateMask(0)


def safe(col, fn, names):
    """fn(col) if the collection has images in the period, else fully masked bands."""
    return ee.Image(ee.Algorithms.If(col.size().gt(0), fn(col).rename(names), masked(names)))


NAMES = ["rain_mm", "ndvi_crop", "lst_c", "et_mm", "pet_mm", "et8_mm", "pet8_mm", "sm_surface", "sm_rootzone", "t2m_c", "pev_mm"]


def period_image(start, end):
    s, e = ee.Date(str(start)), ee.Date(str(end))

    rain = safe(ee.ImageCollection("UCSB-CHC/CHIRPS/V3/DAILY_RNL").filterDate(s, e).select("precipitation"),
                lambda c: c.sum(), ["rain_mm"])

    def ndvi_qa(img):
        return img.select("NDVI").multiply(0.0001).updateMask(img.select("SummaryQA").lte(1))
    # 16-day composites: take those starting up to 8 days before the period so every period is covered.
    ndvi_col = (ee.ImageCollection("MODIS/061/MOD13Q1").merge(ee.ImageCollection("MODIS/061/MYD13Q1"))
                .filterDate(s.advance(-8, "day"), e))
    crop = ee.Image("ESA/WorldCover/v200/2021").select("Map").eq(40)
    ndvi = safe(ndvi_col, lambda c: c.map(ndvi_qa).mean().updateMask(crop), ["ndvi_crop"])

    def lst_qa(img):
        good = img.select("QC_Day").bitwiseAnd(3).eq(0)
        return img.select("LST_Day_1km").multiply(0.02).subtract(273.15).updateMask(good)
    lst = safe(ee.ImageCollection("MODIS/061/MOD11A2").filterDate(s, e), lambda c: c.map(lst_qa).mean(), ["lst_c"])

    et = safe(ee.ImageCollection("MODIS/061/MOD16A2GF").filterDate(s, e).select(["ET", "PET"]),
              lambda c: c.mean().multiply(0.1), ["et_mm", "pet_mm"])
    et8 = safe(ee.ImageCollection("MODIS/061/MOD16A2").filterDate(s, e).select(["ET", "PET"]),
               lambda c: c.mean().multiply(0.1), ["et8_mm", "pet8_mm"])

    sm = safe(ee.ImageCollection("NASA/SMAP/SPL4SMGP/008").filterDate(s, e).select(["sm_surface", "sm_rootzone"]),
              lambda c: c.mean(), ["sm_surface", "sm_rootzone"])

    era = ee.ImageCollection("ECMWF/ERA5_LAND/DAILY_AGGR").filterDate(s, e)
    t2m = safe(era.select("temperature_2m"), lambda c: c.mean().subtract(273.15), ["t2m_c"])
    pev = safe(era.select("potential_evaporation_sum"), lambda c: c.sum().multiply(-1000), ["pev_mm"])

    img = ee.Image.cat([rain, ndvi, lst, et, et8, sm, t2m, pev]).select(NAMES)
    return img.set({"period_start": str(start), "period_end": str(end)})


def to_ee(villages, tol=0.0002):
    v = villages.to_crs("EPSG:4326").copy()
    v["geometry"] = v.geometry.simplify(tol, preserve_topology=True)  # ~20 m default; keeps the request under 10 MB
    return ee.FeatureCollection(v[["unit_id", "geometry"]].__geo_interface__)


def compute(fc, tries=6):
    """computeFeatures with back-off when Earth Engine reports too many concurrent requests."""
    for i in range(tries):
        try:
            return ee.data.computeFeatures({"expression": fc, "fileFormat": "PANDAS_DATAFRAME"})
        except ee.EEException as e:
            if "concurrent" not in str(e) and "Too many" not in str(e) or i == tries - 1:
                raise
            time.sleep(10 * 2 ** i)


def run(villages, year, tol=0.0002):
    fc = to_ee(villages, tol)
    out = []
    for start, end in periods(year):  # one period per request keeps Earth Engine within its concurrency limit
        img = period_image(start, end)
        table = img.reduceRegions(fc, ee.Reducer.mean(), SCALE, CRS).map(lambda f: f.setGeometry(None))
        df = compute(table)
        df["period_start"] = str(start)
        out.append(df.drop(columns=[c for c in ["geo"] if c in df.columns]))
    return pd.concat(out, ignore_index=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--taluka", type=int)
    ap.add_argument("--villages", default="villages.parquet")
    ap.add_argument("--out", default=None)
    ap.add_argument("--simplify", type=float, default=0.0002, help="degrees; state talukas need 0.0005")
    a = ap.parse_args()

    init_ee()
    v = gpd.read_parquet(a.villages)
    if a.taluka:
        v = v[v.taluka_lgd == a.taluka]
    df = run(v, a.year, a.simplify)
    out = a.out or f"baseline_{a.taluka or 'all'}_{a.year}.parquet"
    df.to_parquet(out)
    print(f"{len(v)} villages x {len(periods(a.year))} periods -> {len(df)} rows written to {out}")


if __name__ == "__main__":
    main()
