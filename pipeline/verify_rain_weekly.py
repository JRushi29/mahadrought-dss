"""Check the weekly rainfall table against the 8-day baseline.

Every unit has 52 weeks per year with no gaps, and the annual total from weeks matches the annual total
from the 8-day baseline (same CHIRPS days, grid and shapes) within max(0.5 mm, 0.5%).
Usage: python verify_rain_weekly.py --weekly rain_weekly.parquet --baseline baseline_all.parquet
"""
import argparse
import os
import sys

import pandas as pd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weekly", required=True)
    ap.add_argument("--baseline", required=True)
    a = ap.parse_args()
    w = pd.read_parquet(a.weekly)
    b = pd.read_parquet(a.baseline, columns=["unit_id", "period_start", "rain_mm"])
    b["year"] = b.period_start.str[:4].astype(int)

    failed, lines = [], []
    n_u, years = w.unit_id.nunique(), sorted(w.year.unique())
    lines.append(f"Rows: {len(w)} = {n_u} units x 52 weeks x {len(years)} years ({years[0]}-{years[-1]})")
    if len(w) != n_u * 52 * len(years) or w.duplicated(["unit_id", "year", "week"]).any():
        failed.append("rows != units x 52 x years")
    if w.rain_mm.isna().any():
        failed.append(f"{w.rain_mm.isna().sum()} missing weekly values")

    wy = w.groupby(["unit_id", "year"]).rain_mm.sum()
    by = b[b.year.isin(years)].groupby(["unit_id", "year"]).rain_mm.sum()
    j = pd.concat({"weekly": wy, "eight_day": by}, axis=1).dropna()
    diff = (j.weekly - j.eight_day).abs()
    bad = diff > (0.005 * j.eight_day).clip(lower=0.5)
    lines.append(f"Annual totals compared: {len(j)} unit-years; max diff {diff.max():.2f} mm; over tolerance: {int(bad.sum())}")
    if len(j) == 0 or bad.any():
        failed.append("annual totals differ from the 8-day baseline")

    text = "\n".join(lines + ([f"Checks failed: {failed}"] if failed else ["All checks passed"]))
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("## Weekly rainfall checks\n\n```\n" + text + "\n```\n")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
