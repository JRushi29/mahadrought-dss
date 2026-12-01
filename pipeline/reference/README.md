# Reference files

| File | What it is | Source |
| --- | --- | --- |
| `lgd_villages_solapur.csv` | Official LGD village list for Solapur (1,155 villages) | lgdirectory.gov.in, downloaded 2026-12-01 |
| `village_crosswalk_solapur.csv` | 19 reviewed matches from boundary polygons to current LGD codes (renamed/recoded villages) | Name match within taluka, reviewed 2026-12-01 |
| `declarations_2026_kharif.csv` | Every Maharashtra taluka (LGD code) with its 2026 kharif drought status | Relief & Rehabilitation Dept. GRs below |
| `gr2026_transcription.py` | Taluka names transcribed from the GR annexures, used to build the table above | Read from the GR page images |

## 2026 kharif drought GRs (gr.maharashtra.gov.in)

| Column | GR unique code | Date | Content |
| --- | --- | --- | --- |
| `trigger1_gr_20260926` | 202609261117494941 | 26-09-2026 | 265 talukas where Trigger-1 was activated |
| `declared_gr_20261014` | 202610141255534341 + corrigendum 202610141941482941 | 14-10-2026 | 304 talukas where Trigger-1 and Trigger-2 were met (305 listed; Khanapur and Vita are one taluka) |
| `declared_gr_20261119` | 202611191555481141 | 19-11-2026 | 6 additional talukas after 20% ground truthing |
| `declared_2026` | — | — | Declared in either final GR (310 talukas) |

The GRs give no moderate/severe class. Greater Mumbai and Mumbai Suburban are excluded (fully urban; no taluka-level declaration). The table has 355 talukas from the LGD boundary layer; 45 were not declared.
