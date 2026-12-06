"""Check a baseline table: completeness, plausibility, and 10 values recomputed independently.

The recomputation uses a different code path from baseline.py: one reduceRegion per village,
and rainfall summed day by day instead of summing the images first.
Usage: python verify_baseline.py --table baseline_4248_2024.parquet --villages villages.parquet
"""
import argparse
import os
import sys

import ee
import geopandas as gpd
import pandas as pd

from baseline import CRS, periods
from ee_auth import init_ee

SCALE = 250


def recompute(village_geom, start, end):
    g = ee.Geometry(village_geom)
    s, e = ee.Date(start), ee.Date(end)
    daily = ee.ImageCollection("UCSB-CHC/CHIRPS/V3/DAILY_RNL").filterDate(s, e).select("precipitation")
    rain = ee.Number(daily.map(lambda i: ee.Feature(None, i.reduceRegion(ee.Reducer.mean(), g, SCALE, CRS)))
                     .aggregate_sum("precipitation"))
    t2m = (ee.ImageCollection("ECMWF/ERA5_LAND/DAILY_AGGR").filterDate(s, e).select("temperature_2m")
           .mean().subtract(273.15).reduceRegion(ee.Reducer.mean(), g, SCALE, CRS).get("temperature_2m"))
    return ee.Dictionary({"rain_mm": rain, "t2m_c": t2m}).getInfo()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True)
    ap.add_argument("--villages", default="villages.parquet")
    ap.add_argument("--simplify", type=float, default=0.0002, help="same value the table was built with")
    a = ap.parse_args()
    init_ee()

    df = pd.read_parquet(a.table)
    v = gpd.read_parquet(a.villages).set_index("unit_id").to_crs("EPSG:4326")
    lines, failed = [], []

    n_v, n_p = df.unit_id.nunique(), df.period_start.nunique()
    lines.append(f"Rows: {len(df)} = {n_v} villages x {n_p} periods")
    if len(df) != n_v * n_p:
        failed.append("rows != villages x periods")
    null = (df.isna().mean() * 100).round(1)
    gaps = ", ".join(f"{c} {null[c]}" for c in null.index if null[c] > 0)
    lines.append("Missing values (%): " + (gaps or "none"))
    if df.rain_mm.isna().any():
        failed.append("rainfall has gaps")

    df["year"] = df.period_start.str[:4]
    years = sorted(df.year.unique())
    per_year = df.groupby("year").agg(villages=("unit_id", "nunique"), periods=("period_start", "nunique"))
    if (per_year.villages != n_v).any() or (per_year.periods != 46).any():
        failed.append("some years incomplete")
    annual = df.groupby(["year", "unit_id"]).rain_mm.sum().groupby("year").median()
    lines.append(f"Years: {years[0]}-{years[-1]} ({len(years)}); each complete: {not ((per_year.villages != n_v).any() or (per_year.periods != 46).any())}")
    lines.append("Median village annual rainfall (mm): " + ", ".join(f"{y} {v:.0f}" for y, v in annual.items()))
    if not annual.between(200, 1500).all():
        failed.append("annual rainfall implausible for the Deccan plateau")

    sample = df.sample(10, random_state=1)
    lines.append("\n| Village | Period | rain (table) | rain (recomputed) | t2m (table) | t2m (recomputed) |")
    lines.append("|---|---|---|---|---|---|")
    for _, r in sample.iterrows():
        end = str(dict((str(a), b) for a, b in periods(int(r.period_start[:4])))[r.period_start])
        geom = v.loc[r.unit_id].geometry.simplify(a.simplify, preserve_topology=True).__geo_interface__
        x = recompute(geom, r.period_start, end)
        ok = abs(x["rain_mm"] - r.rain_mm) <= max(0.5, 0.02 * abs(r.rain_mm)) and abs(x["t2m_c"] - r.t2m_c) <= 0.2
        if not ok:
            failed.append(f"mismatch {r.unit_id} {r.period_start}")
        lines.append(f"| {r.unit_id} | {r.period_start} | {r.rain_mm:.1f} | {x['rain_mm']:.1f} | {r.t2m_c:.2f} | {x['t2m_c']:.2f} |")

    # Taluka-mean series for a quick look
    both = df[["et_mm", "et8_mm"]].dropna() if "et8_mm" in df else None
    if both is not None and len(both):
        lines.append(f"8-day ET vs gap-filled ET: r = {both.et_mm.corr(both.et8_mm):.3f}, "
                     f"et8 range {df.et8_mm.min():.1f}-{df.et8_mm.max():.1f} mm, missing {df.et8_mm.isna().mean()*100:.1f}% (reported, not a pass/fail check)")
    if "pet8_mm" in df and df[["pet_mm", "pet8_mm"]].dropna().shape[0]:
        p2 = df[["pet_mm", "pet8_mm"]].dropna()
        lines.append(f"8-day PET vs gap-filled PET: r = {p2.pet_mm.corr(p2.pet8_mm):.3f} (reported, not a pass/fail check)")
    s = df[df.year == years[-1]].groupby("period_start")[["rain_mm", "ndvi_crop", "sm_rootzone"]].mean().round(3)
    lines.append(f"\nArea mean by period, {years[-1]} (rain mm, NDVI on cropland, root-zone soil moisture):")
    lines.append(s.to_string())
    chart = ("\n```mermaid\nxychart-beta\n  title \"Mean rainfall per 8-day period (mm)\"\n"
             f"  x-axis [{', '.join(p[5:] for p in s.index)}]\n  bar [{', '.join(f'{x:.0f}' for x in s.rain_mm)}]\n```\n")

    report = "\n".join(lines)
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("## Baseline check\n\n" + report.replace("\n\n", "\n\n") + chart)
    if failed:
        sys.exit(f"Checks failed: {failed}")
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
