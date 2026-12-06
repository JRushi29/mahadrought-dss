"""Step 4: Drought Manual (2016) Trigger 1 and provisional Trigger 2 per unit, for one season and cut-off date.

Thresholds (Manual for Drought Management, DAC&FW, Dec 2016, Chapter 3):
  Rainfall deviation, Table 3.1: >= -19% normal, -20..-59 deficient, -60..-99 large deficient (scanty), -100 no rain
  SPI, Table 3.2: < -1.0 moderately dry or worse, < -1.5 severely dry or worse
  Dry spell, 3.2.1 B: 4 consecutive weeks, each with rain < 50% of that week's normal, counted from the normal
      monsoon onset (pipeline/reference/onset_normal_imd2020.csv)
  Trigger 1, Table 3.10: dry spell -> yes; no dry spell -> yes only if scanty rain or SPI < -1.5
  Remote sensing, 3.2.2: NDVI deviation -20..-30% moderate, < -30% severe (VCI reported alongside)
  Soil moisture, Table 3.5: MAI 26-50 moderate, 0-25 severe -- NOT used as is: with MODIS AET/PET, MAI is
      about 45-50 even in wet years. Agreed with the user: rank the season MAI against the unit's own
      2001-2025 seasons (current year left out); <= 20th percentile moderate, <= 10th severe (USDM D1/D2).
  Severity, Step 2: severe = all selected groups severe; moderate = 2 of 3 moderate or worse
Provisional: only 2 impact groups (remote sensing, soil moisture) until the Step 5 water-extent group exists,
so moderate needs both groups moderate or worse, and severe needs both severe.

Definitions used here (documented, not from the Manual):
  season = IMD weeks 22 to the last complete week before the cut-off (week 22 starts 28 May, 27 May in leap years)
  rainfall normal and SPI fit = 1991-2020; SPI = gamma fit (loc 0) of season-to-date rainfall
  NDVI, LST: mean of the 8-day periods in the 32 days before the cut-off; NDVI over rainfed cropland
      (ndvi_rainfed.py, agreed with the user) where the unit has any, else all cropland (ndvi_source says which)
  NDVI normal = the unit's linear trend over 2001-2025 (assessed year left out) at the assessed year, because
      cropland NDVI rises ~0.075/decade (irrigation); VCI = position of the detrended value between the
      detrended min and max (agreed with the user). TCI uses LST min/max over 2001-2025 (no trend removed).
  MAI = season-to-date AET / PET x 100 from MODIS (gap-filled product to 2025, 8-day product after)

Usage: python indicators.py --year 2026 --cutoff 09-30 --units talukas_mh.parquet --ndvi ndvi_rainfed.parquet \
         --weekly rain_weekly.parquet [more.parquet] --eightday baseline_all.parquet [more.parquet] --out ind.parquet
"""
import argparse
from datetime import date, timedelta
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

from rain_weekly import imd_weeks

HERE = Path(__file__).parent
NORMAL_YEARS = range(1991, 2021)
SAT_YEARS = range(2001, 2026)


def rain_class(dev):
    if dev <= -99.5:
        return "no rain"
    if dev <= -59.5:
        return "large deficient"
    if dev <= -19.5:
        return "deficient"
    return "normal or excess"


def ndvi_class(dev):
    return "severe" if dev < -30 else "moderate" if dev <= -20 else "normal"


def mai_class(pct):
    return "severe" if pct <= 10 else "moderate" if pct <= 20 else "normal"


def percentile(value, history):
    h = np.array([x for x in history if np.isfinite(x)])
    return 100 * ((h < value).sum() + 0.5 * (h == value).sum()) / len(h)


def spi(value, history):
    a, loc, scale = stats.gamma.fit(history, floc=0)
    return float(stats.norm.ppf(stats.gamma.cdf(value, a, loc, scale)))


def longest_run(flags):
    best = run = 0
    for f in flags:
        run = run + 1 if f else 0
        best = max(best, run)
    return best


def trigger1(dev, s, dry):
    if dry:
        return True
    return dev <= -59.5 or s < -1.5


def grade(rs, sm):
    groups = [rs, sm]
    if all(g == "severe" for g in groups):
        return "severe"
    if all(g in ("moderate", "severe") for g in groups):
        return "moderate"
    return "normal"


def compute(units, weekly, eight, year, cutoff):
    cut = date(year, int(cutoff[:2]), int(cutoff[3:]))
    onset = pd.read_csv(HERE / "reference" / "onset_normal_imd2020.csv", dtype={"onset_mm_dd": str})
    onset = onset.set_index("dist_lgd").onset_mm_dd

    w = weekly.copy()
    ends = {(y, i + 1): e for y in w.year.unique() for i, (_, e) in enumerate(imd_weeks(int(y)))}
    w["end"] = [ends[(y, k)] for y, k in zip(w.year, w.week)]  # first day after the week

    e = eight.copy()
    e["start"] = pd.to_datetime(e.period_start).dt.date
    e["year"] = pd.to_datetime(e.period_start).dt.year

    rows = []
    for _, u in units.iterrows():
        uw = w[w.unit_id == u.unit_id]
        ue = e[e.unit_id == u.unit_id]
        o = onset[u.dist_lgd]
        ons = date(year, int(o[:2]), int(o[3:]))

        def season(y):
            s = uw[(uw.year == y) & (uw.week >= 22)]
            c = cut.replace(year=y)
            return s[s.end <= c + timedelta(days=1)]  # complete weeks only

        cur = season(year)
        if cur.empty:
            continue
        weeks = cur.week.tolist()
        total = cur.rain_mm.sum()
        hist = {y: season(y).rain_mm.sum() for y in NORMAL_YEARS}
        normal = float(np.mean(list(hist.values())))
        dev = 100 * (total - normal) / normal
        s = spi(total, list(hist.values()))

        wk_normal = uw[uw.year.isin(NORMAL_YEARS)].groupby("week").rain_mm.mean()
        after = cur[cur.end > ons + timedelta(days=1)]  # weeks ending after the onset date
        dry_flags = [r.rain_mm < 0.5 * wk_normal[r.week] for r in after.itertuples()]
        dry_weeks = longest_run(dry_flags)
        dry = dry_weeks >= 4

        # last 32 days of 8-day periods before the cut-off
        def window(y):
            c = cut.replace(year=y)
            return ue[(ue.year == y) & (ue.start >= c - timedelta(days=32)) & (ue.start + timedelta(days=8) <= c + timedelta(days=1))]

        col = "ndvi_rainfed" if "ndvi_rainfed" in ue and ue.ndvi_rainfed.notna().any() else "ndvi_crop"
        ndvi_y = {y: window(y)[col].mean() for y in SAT_YEARS if y != year}
        lst_y = {y: window(y).lst_c.mean() for y in SAT_YEARS}
        nd, ls = window(year)[col].mean(), window(year).lst_c.mean()
        yrs = np.array([y for y, v in ndvi_y.items() if np.isfinite(v)])
        vals = np.array([ndvi_y[y] for y in yrs])
        slope, icept = np.polyfit(yrs, vals, 1)
        trend = icept + slope * year
        resid = vals - (icept + slope * yrs)
        ndvi_dev = 100 * (nd - trend) / trend
        vci = 100 * ((nd - trend) - resid.min()) / (resid.max() - resid.min())
        lmin, lmax = np.nanmin(list(lst_y.values())), np.nanmax(list(lst_y.values()))
        tci = 100 * (lmax - ls) / (lmax - lmin)

        def mai_of(y):
            c = cut.replace(year=y)
            se = ue[(ue.year == y) & (ue.start >= date(y, 6, 1)) & (ue.start + timedelta(days=8) <= c + timedelta(days=1))]
            et = se.et_mm.where(se.et_mm.notna(), se.get("et8_mm")).sum()
            pet = se.pet_mm.where(se.pet_mm.notna(), se.get("pet8_mm")).sum()
            return 100 * et / pet if pet > 0 else np.nan

        mai = mai_of(year)
        mai_pct = percentile(mai, [mai_of(y) for y in SAT_YEARS if y != year])

        rs, sm = ndvi_class(ndvi_dev), mai_class(mai_pct)
        rows.append({
            "unit_id": u.unit_id, "year": year, "cutoff": str(cut), "weeks": f"{weeks[0]}-{weeks[-1]}",
            "rain_mm": round(total, 1), "normal_mm": round(normal, 1), "dev_pct": round(dev, 1), "rain_class": rain_class(dev),
            "spi": round(s, 2), "dry_spell_weeks": dry_weeks, "dry_spell": dry, "trigger1": trigger1(dev, s, dry),
            "ndvi_source": "rainfed cropland" if col == "ndvi_rainfed" else "all cropland",
            "ndvi": round(nd, 3), "ndvi_trend": round(trend, 3), "ndvi_dev_pct": round(ndvi_dev, 1), "vci": round(vci, 1), "rs_class": rs,
            "tci": round(tci, 1), "vhi": round(0.5 * vci + 0.5 * tci, 1),
            "mai": round(mai, 1), "mai_pct": round(mai_pct, 1), "sm_class": sm,
            "trigger2_provisional": grade(rs, sm),
        })
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--cutoff", default="09-30", help="MM-DD")
    ap.add_argument("--units", required=True)
    ap.add_argument("--district", type=int, default=496, help="used when units carry no dist_lgd (villages)")
    ap.add_argument("--weekly", nargs="+", required=True)
    ap.add_argument("--eightday", nargs="+", required=True)
    ap.add_argument("--ndvi", help="rainfed NDVI table (ndvi_rainfed.py)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    units = gpd.read_parquet(a.units)
    if "dist_lgd" not in units:
        units["dist_lgd"] = a.district
    weekly = pd.concat([pd.read_parquet(f) for f in a.weekly], ignore_index=True)
    eight = pd.concat([pd.read_parquet(f) for f in a.eightday], ignore_index=True)
    if a.ndvi:
        eight = eight.merge(pd.read_parquet(a.ndvi), on=["unit_id", "period_start"], how="left")
    df = compute(units, weekly, eight, a.year, a.cutoff)
    df.to_parquet(a.out)
    print(f"{len(df)} units; Trigger 1: {int(df.trigger1.sum())}; Trigger 2 (provisional): "
          + ", ".join(f"{k} {v}" for k, v in df.trigger2_provisional.value_counts().items()))


if __name__ == "__main__":
    main()
