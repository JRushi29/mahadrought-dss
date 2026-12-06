"""Step 4: rainfed cropland mask for the vegetation group (agreed with the user, pending review of the result).

Rainfed = ESA WorldCover 2021 cropland whose median Jan-Apr MODIS NDVI over 2016-2025 is below THRESHOLD.
Irrigated rabi/summer crops and perennial crops (sugarcane, orchards) stay green in Jan-Apr; rainfed land is bare.

Run as a script to review the mask: prints the rainfed share of cropland per Solapur taluka and for the state
at three thresholds, and saves a PNG of the Solapur mask.
"""
import urllib.request

import ee
import geopandas as gpd
import pandas as pd

THRESHOLD = 0.30


def dry_season_ndvi():
    def qa(img):
        return img.select("NDVI").multiply(0.0001).updateMask(img.select("SummaryQA").lte(1))
    col = ee.ImageCollection("MODIS/061/MOD13Q1").merge(ee.ImageCollection("MODIS/061/MYD13Q1")) \
        .filterDate("2016-01-01", "2026-01-01").filter(ee.Filter.calendarRange(1, 4, "month"))
    return col.map(qa).median()


def cropland():
    return ee.Image("ESA/WorldCover/v200/2021").select("Map").eq(40)


def rainfed_mask(threshold=THRESHOLD):
    return cropland().And(dry_season_ndvi().lt(threshold))


def main():
    from baseline import CRS, to_ee
    from ee_auth import init_ee
    init_ee()
    rows = []
    for name, path, tol in [("Solapur taluka", "talukas.parquet", 0.0002), ("Maharashtra taluka", "talukas_mh.parquet", 0.0005)]:
        units = gpd.read_parquet(path)
        units["unit_id"] = units["unit_id"].astype(str) if "unit_id" in units else units.taluka_lgd.astype(str)
        fc = to_ee(units, tol)
        bands = [cropland().rename("crop")] + [rainfed_mask(t).rename(f"rf{int(t * 100)}") for t in (0.25, 0.30, 0.35)]
        img = ee.Image.cat(bands).multiply(ee.Image.pixelArea()).divide(1e6)
        t = ee.data.computeFeatures({"expression": img.reduceRegions(fc, ee.Reducer.sum(), 250, CRS)
                                     .map(lambda f: f.setGeometry(None)), "fileFormat": "PANDAS_DATAFRAME"})
        t = t.merge(units.drop(columns="geometry"), on="unit_id")
        for th in ("rf25", "rf30", "rf35"):
            t[th + "_share"] = (100 * t[th] / t.crop).round(1)
        t["level"] = name
        rows.append(t)
    sol = rows[0][["taluka", "crop", "rf25_share", "rf30_share", "rf35_share"]].round(1)
    print("Rainfed share of cropland (%) by Solapur taluka, thresholds 0.25 / 0.30 / 0.35; crop = cropland km2")
    print(sol.sort_values("taluka").to_string(index=False))
    st = rows[1][["crop", "rf25", "rf30", "rf35"]].sum()
    print(f"\nMaharashtra: cropland {st.crop:.0f} km2; rainfed share {100 * st.rf25 / st.crop:.1f} / "
          f"{100 * st.rf30 / st.crop:.1f} / {100 * st.rf35 / st.crop:.1f} %")
    pd.concat(rows).to_csv("rainfed_mask_stats.csv", index=False)

    sol_geom = ee.Geometry.Rectangle([74.607, 17.146, 76.429, 18.554])
    vis = ee.Image(0).where(cropland(), 1).where(rainfed_mask(), 2).selfMask() \
        .visualize(min=1, max=2, palette=["1f77b4", "f2a900"])  # blue irrigated/perennial, amber rainfed
    url = vis.getThumbURL({"region": sol_geom, "dimensions": 1200, "format": "png"})
    urllib.request.urlretrieve(url, "rainfed_mask_solapur.png")
    print("Saved rainfed_mask_solapur.png (amber = rainfed cropland, blue = irrigated/perennial cropland)")


if __name__ == "__main__":
    main()
