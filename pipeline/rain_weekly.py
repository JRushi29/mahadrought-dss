"""Step 4 input: weekly rainfall per unit in IMD standard meteorological weeks, for the Manual's dry-spell rule.

IMD weeks: 52 per year from 1 January, 7 days each, except week 9 (8 days in leap years, holds 29 Feb)
and week 52 (8 days, 24-31 Dec). Rainfall is CHIRPS v3 daily, summed per week, mean over the unit,
on the same fixed 250 m grid as the baseline.

Usage: python rain_weekly.py --first 1991 --last 2025 --units talukas_mh.parquet --simplify 0.0005 --out rain_weekly.parquet
"""
import argparse
import calendar
from datetime import date, timedelta

import ee
import geopandas as gpd
import pandas as pd

from baseline import CRS, SCALE, compute, to_ee
from ee_auth import init_ee


def imd_weeks(year):
    starts = [date(year, 1, 1) + timedelta(days=7 * i) for i in range(52)]
    if calendar.isleap(year):
        starts = starts[:9] + [s + timedelta(days=1) for s in starts[9:]]
    ends = starts[1:] + [date(year + 1, 1, 1)]
    return list(zip(starts, ends))


def year_image(year):
    chirps = ee.ImageCollection("UCSB-CHC/CHIRPS/V3/DAILY_RNL").select("precipitation")
    bands = [chirps.filterDate(str(s), str(e)).sum().rename(f"w{i + 1:02d}") for i, (s, e) in enumerate(imd_weeks(year))]
    return ee.Image.cat(bands)


def run(units, year, tol):
    fc = to_ee(units, tol)
    table = year_image(year).reduceRegions(fc, ee.Reducer.mean(), SCALE, CRS).map(lambda f: f.setGeometry(None))
    wide = compute(table).drop(columns=["geo"], errors="ignore")
    long = wide.melt(id_vars="unit_id", var_name="week", value_name="rain_mm")
    long["week"] = long.week.str[1:].astype(int)
    starts = {i + 1: str(s) for i, (s, _) in enumerate(imd_weeks(year))}
    long["year"] = year
    long["week_start"] = long.week.map(starts)
    return long[["unit_id", "year", "week", "week_start", "rain_mm"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", type=int, required=True)
    ap.add_argument("--last", type=int, required=True)
    ap.add_argument("--units", default="villages.parquet")
    ap.add_argument("--simplify", type=float, default=0.0002)
    ap.add_argument("--out", default="rain_weekly.parquet")
    a = ap.parse_args()

    init_ee()
    units = gpd.read_parquet(a.units)
    out = []
    for y in range(a.first, a.last + 1):
        out.append(run(units, y, a.simplify))
        print(f"{y}: {len(out[-1])} rows")
    pd.concat(out, ignore_index=True).to_parquet(a.out)


if __name__ == "__main__":
    main()
