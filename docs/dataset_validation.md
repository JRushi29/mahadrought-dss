# Dataset validation — 2026-12-01

Result of the *Validate datasets (Step 2)* workflow ([run 46590979278](https://github.com/JRushi29/mahadrought-dss/actions/runs/46590979278)): 26/26 assets load, cover Solapur and have the bands the pipeline reads. Dates are first/last image over Solapur; age is days since the newest image. Scale is the nominal scale of the first band.

| Asset | Status | First | Last | Age (d) | Scale (m) | Notes |
|---|---|---|---|---|---|---|
| `UCSB-CHC/CHIRPS/V3/DAILY_SAT` | OK | 1998-01-01 | 2026-10-31 | 31 | 5566 |  |
| `UCSB-CHC/CHIRPS/V3/DAILY_RNL` | OK | 1981-01-01 | 2026-10-31 | 31 | 5566 |  |
| `UCSB-CHG/CHIRPS/DAILY` | OK | 1981-01-01 | 2026-09-30 | 62 | 5566 |  |
| `NASA/GPM_L3/IMERG_V07` | OK | 1998-01-01 | 2026-11-30 | 1 | 11132 |  |
| `ECMWF/ERA5_LAND/DAILY_AGGR` | OK | 1950-01-02 | 2026-11-23 | 8 | 11132 |  |
| `MODIS/061/MOD16A2GF` | OK | 2000-01-01 | 2025-12-27 | 339 | 463 |  |
| `MODIS/061/MOD13Q1` | OK | 2000-02-18 | 2026-11-01 | 30 | 232 |  |
| `MODIS/061/MYD13Q1` | OK | 2002-07-04 | 2026-11-09 | 22 | 232 |  |
| `NASA/VIIRS/002/VNP13A1` | OK | 2012-01-17 | 2026-10-24 | 38 | 463 |  |
| `MODIS/061/MOD11A2` | OK | 2000-02-18 | 2026-11-17 | 14 | 927 |  |
| `MODIS/061/MCD15A3H` | OK | 2002-07-04 | 2026-11-21 | 10 | 463 |  |
| `COPERNICUS/S2_SR_HARMONIZED` | OK | 2015-11-14 | 2026-11-29 | 2 | 60 |  |
| `LANDSAT/LC09/C02/T1_L2` | OK | 2021-11-13 | 2026-11-26 | 5 | 30 |  |
| `LANDSAT/LC08/C02/T1_L2` | OK | 2013-04-11 | 2026-11-16 | 15 | 30 |  |
| `NASA/SMAP/SPL4SMGP/008` | OK | 2015-03-31 | 2026-11-28 | 3 | 10593 |  |
| `COPERNICUS/S1_GRD` | OK | 2015-02-24 | 2026-12-01 | 0 | 10 |  |
| `JRC/GSW1_4/GlobalSurfaceWater` | OK |  |  |  | 30 |  |
| `JRC/GSW1_4/MonthlyHistory` | OK | 1984-03-01 | 2021-12-01 | 1826 | 30 |  |
| `ESA/WorldCover/v200` | OK | 2021-01-01 | 2021-01-01 | 2160 | 9 |  |
| `GOOGLE/DYNAMICWORLD/V1` | OK | 2015-11-14 | 2026-11-29 | 2 | 10 |  |
| `COPERNICUS/DEM/GLO30` | OK | 2006-01-01 | 2006-01-01 | 7639 | 31 |  |
| `OpenLandMap/SOL/SOL_TEXTURE-CLASS_USDA-TT_M/v02` | OK |  |  |  | 232 |  |
| `IDAHO_EPSCOR/TERRACLIMATE` | OK | 1958-01-01 | 2024-12-01 | 730 | 4638 |  |
| `NASA/GDDP-CMIP6` | OK | 1950-01-01 | 2100-12-31 | -27058 | 27830 |  |
| `WorldPop/GP/100m/pop` | OK | 2000-01-01 | 2020-01-01 | 2526 | 93 |  |
| `GOOGLE/Research/open-buildings/v3/polygons` | OK |  |  |  |  |  |

## What this means for the pipeline

| Finding | Consequence |
| --- | --- |
| CHIRPS v3 runs about a month behind (newest: 31 Oct) | Use CHIRPS v3 for the 1981– baseline and SPI; use IMERG (1 day behind) for the current weeks and dry spells, bias-corrected to CHIRPS |
| MOD16A2GF (gap-filled ET) is published yearly; newest is Dec 2025 | Fine for the baseline only. Current-season ET needs the 8-day MOD16A2 or ERA5-Land evaporation — to add in Step 3 |
| TerraClimate ends Dec 2024; JRC monthly water ends Dec 2021 | Baseline/history only. Current water extent comes from Sentinel-1/2 |
| SMAP L4 3 days, ERA5-Land 8 days, MODIS NDVI/LST 2–4 weeks, Sentinel-1/2 0–2 days | All usable for an 8-day update cycle |
| CHIRPS v2 stopped at 30 Sep 2026 in this check | Kept for continuity only; not used for live monitoring |
