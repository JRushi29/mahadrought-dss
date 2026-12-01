# mahadrought-dss

MahaDrought-DSS: open-data drought monitoring and decision support pilot for Maharashtra (Solapur district).

**Status:** Step 1 — boundaries. Pilot, open data only; outputs are decision support, not official drought declarations.

## How it runs

- **Processing:** GitHub Actions runs the Python pipeline in `pipeline/` against Google Earth Engine using a service account.
- **Storage:** outputs are published as dated GitHub Releases (not committed).
- **Portal:** a static site on GitHub Pages (from Step 8).

## Configuration

| Name | Kind | Purpose |
| --- | --- | --- |
| `EE_SERVICE_ACCOUNT_KEY` | Actions secret | Service-account JSON key (read-only Earth Engine roles) |
| `EE_PROJECT` | Actions variable | Google Cloud project ID used for Earth Engine |

Never commit key files; `*.json` is ignored by `.gitignore`.

## Checks

- **Step 0:** the *Check Earth Engine access* workflow authenticates and computes Solapur district's area, failing if it is more than 10% from the Census 2011 value (14,895 km²).
- **Step 1:** the *Build boundaries* workflow builds district, taluka, village and watershed layers and publishes them as the `boundaries-v1` release. It fails unless: 11 talukas; at least 97% of the official LGD village list linked to a polygon; no invalid geometry; villages sum to the district area within 2%; no village in the wrong taluka.

## Data sources and credits

| Layer | Source | Credit |
| --- | --- | --- |
| District, talukas, villages | LGD polygons compiled in [yashveeeeeeer/india-geodata](https://github.com/yashveeeeeeer/india-geodata) | Local Government Directory, MoPR |
| Official village list | `pipeline/reference/lgd_villages_solapur.csv`, downloaded from lgdirectory.gov.in on 2026-12-01 | Local Government Directory, MoPR |
| Micro-watersheds | SLUSI micro-watersheds compiled in [ramSeraph/indian_water_features](https://github.com/ramSeraph/indian_water_features) | Soil & Land Use Survey of India |
