"""Step 4 check: compare taluka indicators with the Maharashtra 2026 kharif drought GRs.

  Trigger 1 (ours)              vs  trigger1_gr_20260926  (GR 26-09-2026, 265 talukas)
  Trigger 1 and Trigger 2 provisional moderate/severe (ours)  vs  declared_2026  (GRs 14-10 and 19-11-2026, 310)
Reports the confusion matrix, probability of detection (POD), false alarm ratio (FAR), accuracy and
Cohen's kappa, and writes the per-taluka comparison to CSV.

Usage: python validate_declarations.py --indicators ind_talukas_2026_0930.parquet [more cut-offs...] --out cmp
"""
import argparse
import os
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent


def scores(ours, official):
    tp = int((ours & official).sum()); fp = int((ours & ~official).sum())
    fn = int((~ours & official).sum()); tn = int((~ours & ~official).sum())
    n = tp + fp + fn + tn
    acc = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / n ** 2
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn,
            "POD": round(tp / (tp + fn), 3) if tp + fn else None,
            "FAR": round(fp / (tp + fp), 3) if tp + fp else None,
            "accuracy": round(acc, 3), "kappa": round((acc - pe) / (1 - pe), 3) if pe < 1 else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--indicators", nargs="+", required=True)
    ap.add_argument("--out", default="cmp")
    a = ap.parse_args()

    decl = pd.read_csv(HERE / "reference" / "declarations_2026_kharif.csv")
    decl["unit_id"] = decl.taluka_lgd.astype(str)
    rows, lines = [], []
    for f in a.indicators:
        ind = pd.read_parquet(f)
        j = decl.merge(ind, on="unit_id", how="left")
        missing = int(j.trigger1.isna().sum())
        t1 = scores(j.trigger1.fillna(False).astype(bool), j.trigger1_gr_20260926.astype(bool))
        ours_decl = j.trigger1.fillna(False).astype(bool) & j.trigger2_provisional.fillna("normal").ne("normal")
        t2 = scores(ours_decl, j.declared_2026.astype(bool))
        cut = ind.cutoff.iloc[0]
        rows += [{"cutoff": cut, "compare": "Trigger 1 vs GR 26-09", **t1, "missing": missing},
                 {"cutoff": cut, "compare": "T1 + T2 (prov.) vs declared", **t2, "missing": missing}]
        j.to_csv(f"{a.out}_{cut}.csv", index=False)

    table = pd.DataFrame(rows)
    text = table.to_string(index=False)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("## 2026 declarations vs indicators\n\n```\n" + text + "\n```\n")
    table.to_csv(f"{a.out}_scores.csv", index=False)


if __name__ == "__main__":
    main()
