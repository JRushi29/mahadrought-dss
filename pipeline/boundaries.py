"""Step 1: district, taluka, village and watershed layers for the pilot district.

Sources (open, downloaded from GitHub Releases):
  - LGD district/sub-district/village polygons, yashveeeeeeer/india-geodata (credit: LGD)
  - SLUSI micro-watersheds, ramSeraph/indian_water_features (credit: SLUSI)
Reference files in pipeline/reference/:
  - lgd_villages_solapur.csv     official LGD village list (lgdirectory.gov.in, 2026-12-01)
  - village_crosswalk_solapur.csv reviewed polygon -> LGD code matches for renamed/recoded villages

Writes GeoJSON + GeoParquet to outputs/boundaries/ and a checks.json report.
Exits non-zero if any check fails.
"""
import json
import sys
import urllib.request
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyarrow.dataset as ds
import pyarrow.compute as pc
import yaml

HERE = Path(__file__).parent
CFG = yaml.safe_load((HERE / "config.yaml").read_text())
B = CFG["boundaries"]
CACHE = Path(B["cache_dir"])
OUT = Path("outputs/boundaries")
UTM = "EPSG:32643"


def fetch(url):
    path = CACHE / url.rsplit("/", 1)[1]
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {url}")
        urllib.request.urlretrieve(url, path)
    return path


def read_bbox(path, bounds):
    """Read only rows whose bbox overlaps bounds (files carry a bbox struct column)."""
    x0, y0, x1, y1 = bounds
    f = (pc.field("bbox", "xmax") >= x0) & (pc.field("bbox", "xmin") <= x1) & \
        (pc.field("bbox", "ymax") >= y0) & (pc.field("bbox", "ymin") <= y1)
    df = ds.dataset(path).to_table(filter=f).drop(["bbox"]).to_pandas()
    return gpd.GeoDataFrame(df, geometry=gpd.GeoSeries.from_wkb(df.geometry), crs="OGC:CRS84")


def km2(g):
    return g.to_crs(UTM).area / 1e6


def build():
    dist_code = B["district_lgd"]

    district = gpd.read_parquet(fetch(B["lgd_districts_url"]))
    district = district[district.dist_lgd == dist_code][["dist_lgd", "dtname", "dtcode11", "geometry"]]

    talukas = gpd.read_parquet(fetch(B["lgd_subdistricts_url"]))
    talukas = talukas[talukas.dist_lgd == dist_code]
    talukas = talukas.rename(columns={"subdt_lgd": "taluka_lgd", "sdtname": "taluka"})[
        ["taluka_lgd", "taluka", "sdtcode11", "geometry"]]

    raw = pd.read_parquet(fetch(B["lgd_villages_url"]), filters=[("dist_lgd", "=", dist_code)])
    raw = gpd.GeoDataFrame(raw, geometry=gpd.GeoSeries.from_wkb(raw.geometry), crs="OGC:CRS84")

    lgd = pd.read_csv(HERE / "reference/lgd_villages_solapur.csv")
    xw = pd.read_csv(HERE / "reference/village_crosswalk_solapur.csv")

    # Assign each polygon its current LGD code: exact code, then reviewed crosswalk.
    raw["lgd_code"] = raw.vil_lgd.where(raw.vil_lgd.isin(lgd.lgd_code))
    raw["link"] = raw.lgd_code.notna().map({True: "exact", False: None})
    xmap = dict(zip(xw.polygon_objectid, xw.lgd_code))
    by_name = raw.OBJECTID.isin(xmap) & raw.lgd_code.isna()
    raw.loc[by_name, "lgd_code"] = raw.loc[by_name, "OBJECTID"].map(xmap)
    raw.loc[by_name, "link"] = "name_match"
    raw["link"] = raw.link.fillna("no_lgd_code")

    # Stable id: LGD code, else SOL-NC-<OBJECTID>; dissolve multi-part villages.
    raw["unit_id"] = raw.lgd_code.astype("Int64").astype(str)
    nc = raw.lgd_code.isna()
    raw.loc[nc, "unit_id"] = "SOL-NC-" + raw.loc[nc, "OBJECTID"].astype(str)
    raw["name"] = raw.vilnam_soi.str.strip()
    villages = raw.dissolve(by="unit_id", aggfunc={"lgd_code": "first", "link": "first", "name": "first",
                                                   "subdt_lgd": "first", "vilcode11": "first"}).reset_index()
    villages = villages.merge(lgd[["lgd_code", "name", "name_local", "category"]].rename(columns={"name": "lgd_name"}),
                              on="lgd_code", how="left")
    villages["name"] = villages.lgd_name.fillna(villages.name)
    villages = villages.drop(columns="lgd_name").rename(columns={"subdt_lgd": "taluka_lgd", "vilcode11": "census2011"})
    villages = villages.merge(talukas[["taluka_lgd", "taluka"]], on="taluka_lgd", how="left")
    villages["area_km2"] = km2(villages).round(3)

    # SLUSI micro-watersheds touching the district, kept whole, with share inside the district.
    dgeom = district.union_all()
    mws = read_bbox(fetch(B["slusi_mws_url"]), district.total_bounds)
    mws = mws[mws.intersects(dgeom)].rename(columns={"MWS": "mws_code", "SUBWATERSH": "subwatershed_code",
                                                     "WATERSHED": "watershed_code"})
    mws = mws[["mws_code", "subwatershed_code", "watershed_code", "geometry"]].copy()
    mws["area_km2"] = km2(mws).round(3)
    inside = gpd.GeoSeries(mws.intersection(dgeom), crs=mws.crs)
    mws["share_in_district"] = (km2(inside) / mws.area_km2).round(3)

    def roll_up(code):
        g = mws.dissolve(by=code).reset_index()[[code, "geometry"]]
        g["area_km2"] = km2(g).round(3)
        g["share_in_district"] = (km2(gpd.GeoSeries(g.intersection(dgeom), crs=g.crs)) / g.area_km2).round(3)
        return g

    return {"district": district, "talukas": talukas, "villages": villages, "mws": mws,
            "subwatersheds": roll_up("subwatershed_code"), "watersheds": roll_up("watershed_code")}, lgd


def check(layers, lgd):
    v, d, t = layers["villages"], layers["district"], layers["talukas"]
    d_km2 = km2(d).sum()
    union = v.to_crs(UTM).union_all()
    dgeom = d.to_crs(UTM).union_all()
    linked = set(v.lgd_code.dropna().astype(int))
    results = {
        "talukas": len(t),
        "village_units": len(v),
        "lgd_villages": len(lgd),
        "lgd_villages_linked": len(linked & set(lgd.lgd_code)),
        "lgd_link_share": round(len(linked & set(lgd.lgd_code)) / len(lgd), 4),
        "units_without_lgd_code": int((v.link == "no_lgd_code").sum()),
        "invalid_geometries": int((~v.is_valid).sum()),
        "district_km2": round(d_km2, 1),
        "village_area_diff_share": round(abs(km2(v).sum() - d_km2) / d_km2, 4),
        "gap_or_overlap_km2": round((dgeom.symmetric_difference(union)).area / 1e6, 2),
        "taluka_mismatch": int((v.merge(lgd[["lgd_code", "taluka_lgd"]], on="lgd_code", suffixes=("", "_lgd"))
                                .query("taluka_lgd != taluka_lgd_lgd").shape[0])),
        "mws_mostly_inside": int((layers["mws"].share_in_district >= 0.5).sum()),
    }
    rules = {
        "talukas": lambda x: x == B["expected_talukas"],
        "lgd_link_share": lambda x: x >= B["min_lgd_link_share"],
        "invalid_geometries": lambda x: x == 0,
        "village_area_diff_share": lambda x: x <= 0.02,
        "gap_or_overlap_km2": lambda x: x <= 0.01 * d_km2,
        "taluka_mismatch": lambda x: x == 0,
    }
    failed = [k for k, ok in rules.items() if not ok(results[k])]
    results["failed"] = failed
    return results


def main():
    layers, lgd = build()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, g in layers.items():
        g.to_parquet(OUT / f"{name}.parquet")
        g.to_file(OUT / f"{name}.geojson", driver="GeoJSON")
    results = check(layers, lgd)
    (OUT / "checks.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))
    if results["failed"]:
        sys.exit(f"Checks failed: {results['failed']}")


if __name__ == "__main__":
    main()
