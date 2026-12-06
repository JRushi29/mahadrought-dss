# Step 4 — drought indicators: method and decisions

The indicator engine (`pipeline/indicators.py`) follows the **Manual for Drought Management (DAC&FW, Dec 2016),
Chapter 3**, with the departures below. Each was agreed with the project owner on 2026-12-06.

## Trigger 1 (Manual Table 3.10)

| Element | Rule | Source |
|---|---|---|
| Rainfall deviation | Season-to-date rain vs 1991–2020 normal; ≥ −19% normal, −20 to −59 deficient, −60 to −99 large deficient (scanty) | Manual Table 3.1 |
| SPI | Gamma fit (location 0) of season-to-date rain, 1991–2020 | Manual Table 3.2 |
| Dry spell | 4 consecutive IMD weeks, each < 50% of that week's 1991–2020 normal, counted from the district's normal onset | Manual 3.2.1 B |
| Trigger 1 | Dry spell → yes; otherwise yes only if scanty rain or SPI < −1.5 | Manual Table 3.10 |

- **Rainfall:** CHIRPS v3 daily, summed per IMD standard week (`rain_weekly.py`). Season = IMD weeks 22 to the last complete week before the cut-off (week 22 starts 28 May).
- **Normal period:** 1991–2020, IMD style (decision: 30-year normal rather than the 2001–2025 satellite period).
- **Onset dates:** IMD 2020 new normal onset (1961–2019) of the nearest station per district (`pipeline/reference/onset_normal_imd2020.csv`).

## Trigger 2 (Manual Table 3.11) — provisional

The Manual grades any 3 of 4 impact groups. Sown area is not openly available, and the hydrology group will come from the Step 5 water-extent proxy. **Until then, Trigger 2 uses two groups:** moderate needs both groups moderate or worse; severe needs both severe.

| Group | Indicator | Classes | Departure from the Manual |
|---|---|---|---|
| Remote sensing | NDVI deviation over **rainfed cropland**, mean of the 32 days before the cut-off | −20 to −30% moderate, < −30% severe (Manual 3.2.2) | Normal = the unit's **linear 2001–2025 trend** at the assessed year (cropland NDVI rises ≈0.075 per decade in Solapur); VCI from detrended values |
| Soil moisture | MAI = season-to-date MODIS AET / PET × 100 | **≤ 20th percentile moderate, ≤ 10th severe** of the unit's own 2001–2025 seasons | Manual Table 3.5 uses absolute MAI (26–50 moderate, ≤ 25 severe), but MODIS AET/PET is ≈45–50 even in wet years |

**Rainfed cropland mask** (`rainfed_mask.py`): ESA WorldCover 2021 cropland whose median March–April MODIS NDVI (2016–2025) is below 0.35. This makes 75% of Maharashtra cropland rainfed, against ≈82% in official statistics (17.9% irrigated in 2010). A January–April window was rejected: it marked only 26% rainfed, because rabi on residual moisture is still green then. Units without rainfed cropland fall back to all-cropland NDVI (`ndvi_source`).

**ET/PET sources:** MOD16A2GF (gap-filled, released yearly) up to 2025; MOD16A2 8-day from 2021 for the current season. The two products agree over 2021–2025: ET r = 0.997, PET r = 0.999.

## Also reported (not graded)

VCI, TCI (LST min–max 2001–2025) and VHI = 0.5 VCI + 0.5 TCI.

## Not yet done

- Hydrology group (Step 5 water extent), after which Trigger 2 uses the Manual's 3-group rule
- Composite D0–D4 index
- Light-soil 3-week dry spell variant
- 2020 revision of the Manual: tables to be swapped in if they differ
