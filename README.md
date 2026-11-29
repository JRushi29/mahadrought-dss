# mahadrought-dss

MahaDrought-DSS: open-data drought monitoring and decision support pilot for Maharashtra (Solapur district).

**Status:** Step 0 — setup. Pilot, open data only; outputs are decision support, not official drought declarations.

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
