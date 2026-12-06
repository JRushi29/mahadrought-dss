"""Step 4: rainfed cropland mask for the vegetation group.

Rainfed = ESA WorldCover 2021 cropland whose median Mar-Apr MODIS NDVI over 2016-2025 is below 0.35
(agreed with the user on 2026-12-06: 75% of Maharashtra cropland rainfed vs ~82% in official statistics).
Irrigated summer crops and perennial crops (sugarcane, orchards) stay green in the dry season; rainfed land is bare.
Review run: prints the rainfed share of cropland per Solapur taluka and for the state for each window and
threshold (Maharashtra's irrigated share was 17.9% in 2010 per the Economic Survey, i.e. ~82% rainfed).
"""
import ee
import geopandas as gpd
import pandas as pd

THRESHOLD = 0.35


def dry_season_ndvi(months=(3, 4)):
    def qa(img):
        return img.select("NDVI").multiply(0.0001).updateMask(img.select("SummaryQA").lte(1))
    col = ee.ImageCollection("MODIS/061/MOD13Q1").merge(ee.ImageCollection("MODIS/061/MYD13Q1")) \
        .filterDate("2016-01-01", "2026-01-01").filter(ee.Filter.calendarRange(months[0], months[1], "month"))
    return col.map(qa).median()


def cropland():
    return ee.Image("ESA/WorldCover/v200/2021").select("Map").eq(40)


def rainfed_mask(threshold=THRESHOLD, months=(3, 4)):
    return cropland().And(dry_season_ndvi(months).lt(threshold))


def main():
    from baseline import CRS, to_ee
    from ee_auth import init_ee
    init_ee()
    combos = [(m, t) for m in [(1, 4), (3, 4)] for t in (0.25, 0.30, 0.35, 0.40)]
    key = lambda m, t: f"m{m[0]}{m[1]}_t{int(t * 100)}"
    bands = [cropland().rename("crop")] + [rainfed_mask(t, m).rename(key(m, t)) for m, t in combos]
    img = ee.Image.cat(bands).multiply(ee.Image.pixelArea()).divide(1e6)
    out = []
    for name, path, tol in [("solapur", "talukas.parquet", 0.0002), ("state", "talukas_mh.parquet", 0.0005)]:
        units = gpd.read_parquet(path)
        units["unit_id"] = units.taluka_lgd.astype(str)
        fc = to_ee(units, tol)
        t = ee.data.computeFeatures({"expression": img.reduceRegions(fc, ee.Reducer.sum(), 250, CRS)
                                     .map(lambda f: f.setGeometry(None)), "fileFormat": "PANDAS_DATAFRAME"})
        t = t.merge(units.drop(columns="geometry"), on="unit_id")
        t["level"] = name
        out.append(t)
    sol, st = out
    print("Rainfed share of cropland (%). Columns: months (Jan-Apr / Mar-Apr) x NDVI threshold")
    cols = [key(m, t) for m, t in combos]
    s_tab = sol[["taluka"] + cols].copy()
    for c in cols:
        s_tab[c] = (100 * sol[c] / sol.crop).round(0)
    print(s_tab.sort_values("taluka").to_string(index=False))
    print("\nMaharashtra: " + ", ".join(f"{c} {100 * st[c].sum() / st.crop.sum():.0f}%" for c in cols))
    pd.concat(out).to_csv("rainfed_mask_stats.csv", index=False)


if __name__ == "__main__":
    main()
