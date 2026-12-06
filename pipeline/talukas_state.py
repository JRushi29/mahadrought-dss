"""Step 4 input: taluka polygons for all of Maharashtra, for the state-wide declaration check.

Source: LGD sub-district polygons (same file as Step 1).
Handling of polygons without an LGD code (subdt_lgd == 0):
  - a piece named like a coded taluka (Trimbakeshwar 17.7 km2, Shevgaon 2.3 km2) is merged into it
  - Mumbai City / Mumbai Suburban are left out, as in the 2026 declarations table
  - the unnamed 351 km2 piece in Amravati district (next to Dharni and Chikhaldara) is left out
Writes outputs/boundaries/talukas_mh.parquet; exits non-zero if a check fails.
"""
import sys

import geopandas as gpd
import pandas as pd
from shapely.validation import make_valid

from boundaries import B, HERE, OUT, fetch, km2

MH_AREA_KM2 = 307713  # Census of India 2011


def build():
    t = gpd.read_parquet(fetch(B["lgd_subdistricts_url"]))
    t = t[t.stname.str.upper().str.contains("MAHARASHTRA")].copy()
    t["geometry"] = t.geometry.apply(make_valid)

    coded = t[t.subdt_lgd != 0]
    names = coded.drop_duplicates("sdtname").set_index("sdtname").subdt_lgd
    loose = t[(t.subdt_lgd == 0) & t.sdtname.isin(names.index)].copy()
    loose["subdt_lgd"] = loose.sdtname.map(names)
    for _, r in loose.iterrows():
        print(f"merged uncoded piece '{r.sdtname}' ({km2(gpd.GeoSeries([r.geometry], crs=t.crs)).iloc[0]:.1f} km2) into {r.subdt_lgd}")

    keep = pd.concat([coded, loose])
    attrs = coded.drop_duplicates("subdt_lgd").set_index("subdt_lgd")[["sdtname", "dtname", "dist_lgd"]]
    out = keep.dissolve(by="subdt_lgd").drop(columns=["sdtname", "dtname", "dist_lgd"], errors="ignore").join(attrs)
    out = out.reset_index().rename(columns={"subdt_lgd": "taluka_lgd", "sdtname": "taluka", "dtname": "district"})
    out["unit_id"] = out.taluka_lgd.astype(str)
    return gpd.GeoDataFrame(out[["unit_id", "taluka_lgd", "taluka", "district", "dist_lgd", "geometry"]],
                            crs=t.crs).to_crs("EPSG:4326")


def check(t):
    decl = pd.read_csv(HERE / "reference" / "declarations_2026_kharif.csv")
    area = km2(t).sum()
    checks = {
        "talukas": len(t),
        "declaration talukas without polygon": len(set(decl.taluka_lgd) - set(t.taluka_lgd)),
        "invalid geometries": int((~t.is_valid).sum()),
        "area km2": round(area),
        "area diff vs census %": round(100 * (area - MH_AREA_KM2) / MH_AREA_KM2, 2),
    }
    failed = [k for k, ok in [
        ("talukas", checks["talukas"] == len(decl)),
        ("declaration talukas without polygon", checks["declaration talukas without polygon"] == 0),
        ("invalid geometries", checks["invalid geometries"] == 0),
        # Mumbai (~500 km2) and the uncoded Amravati piece are left out, so allow 1%
        ("area diff vs census %", abs(checks["area diff vs census %"]) <= 1.0),
    ] if not ok]
    return checks, failed


def main():
    t = build()
    checks, failed = check(t)
    for k, v in checks.items():
        print(f"{k}: {v}")
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_parquet(OUT / "talukas_mh.parquet")
    if failed:
        sys.exit(f"Checks failed: {failed}")
    print("All checks passed")


if __name__ == "__main__":
    main()
