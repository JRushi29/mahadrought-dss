"""Step 2: check every dataset in datasets.yaml loads and covers Solapur.

For each asset: type, bands present, first/last date over Solapur, nominal scale,
age of newest image. Writes outputs/validation/assets.csv and a Markdown table
(also appended to the GitHub job summary). Exits non-zero if any asset fails.
"""
import csv
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import ee
import yaml

from ee_auth import init_ee

HERE = Path(__file__).parent
DATASETS = yaml.safe_load((HERE / "datasets.yaml").read_text())["datasets"]
AOI_BOUNDS = yaml.safe_load((HERE / "config.yaml").read_text())["area"]["bbox"]
OUT = Path("outputs/validation")


def date(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date()


def check(d, aoi):
    r = {"id": d["id"], "use": d["use"], "status": "OK", "type": "", "bands_missing": "",
         "first_date": "", "last_date": "", "age_days": "", "scale_m": "", "notes": ""}
    info = ee.data.getAsset(d["id"])
    r["type"] = info["type"]
    want = d.get("bands", [])

    if r["type"] == "TABLE":
        n = ee.FeatureCollection(d["id"]).filterBounds(aoi).limit(1).size().getInfo()
        if n == 0:
            r["status"], r["notes"] = "NEEDS CHECK", "no features over Solapur"
        return r

    if r["type"] == "IMAGE":
        img = ee.Image(d["id"])
        stats = {"bands": img.bandNames(), "scale": img.select(0).projection().nominalScale(),
                 "covers": img.select(0).geometry().intersects(aoi, 1000)}
    else:  # IMAGE_COLLECTION
        col = ee.ImageCollection(d["id"]).filterBounds(aoi)
        first = col.limit(1, "system:time_start").first()
        last = col.limit(1, "system:time_start", False).first()
        stats = {"bands": first.bandNames(), "scale": first.select(0).projection().nominalScale(),
                 "t0": first.get("system:time_start"), "t1": last.get("system:time_start"),
                 "covers": col.limit(1).size().gt(0)}
    s = ee.Dictionary(stats).getInfo()

    missing = [b for b in want if b not in s["bands"]]
    r["bands_missing"] = " ".join(missing)
    r["scale_m"] = round(s["scale"])
    if s.get("t0"):
        r["first_date"], r["last_date"] = date(s["t0"]), date(s["t1"])
        r["age_days"] = (datetime.now(timezone.utc).date() - r["last_date"]).days

    problems = []
    if not s["covers"]:
        problems.append("does not cover Solapur")
    if missing:
        problems.append("missing bands: " + ", ".join(missing))
    if d.get("live") and r["age_days"] != "" and r["age_days"] > d["max_age_days"]:
        problems.append(f"newest image {r['age_days']} days old (limit {d['max_age_days']})")
    if problems:
        r["status"], r["notes"] = "NEEDS CHECK", "; ".join(problems)
    return r


def main():
    init_ee()
    aoi = ee.Geometry.Rectangle(AOI_BOUNDS)
    rows = []
    for d in DATASETS:
        try:
            rows.append(check(d, aoi))
        except Exception as e:  # asset missing, renamed, or not readable
            rows.append({"id": d["id"], "use": d["use"], "status": "NEEDS CHECK", "notes": str(e)[:200]})
        print(f"{rows[-1]['status']:12} {d['id']} {rows[-1].get('notes', '')}")

    OUT.mkdir(parents=True, exist_ok=True)
    cols = ["id", "status", "type", "first_date", "last_date", "age_days", "scale_m", "bands_missing", "notes", "use"]
    with open(OUT / "assets.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    md = ["| Asset | Status | First | Last | Age (d) | Scale (m) | Notes |", "|---|---|---|---|---|---|---|"]
    md += [f"| `{r['id']}` | {r['status']} | {r.get('first_date', '')} | {r.get('last_date', '')} | "
           f"{r.get('age_days', '')} | {r.get('scale_m', '')} | {r.get('notes', '')} |" for r in rows]
    (OUT / "assets.md").write_text("\n".join(md) + "\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("## Dataset validation\n\n" + "\n".join(md) + "\n")

    bad = [r["id"] for r in rows if r["status"] != "OK"]
    print(f"\n{len(rows) - len(bad)}/{len(rows)} OK")
    if bad:
        sys.exit(f"Needs check: {bad}")


if __name__ == "__main__":
    main()
