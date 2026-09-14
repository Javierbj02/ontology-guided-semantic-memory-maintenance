"""Compute statistics from stored schema-valid runs, grouped by case and backend because candidates within a run are dependent."""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import statistics as st
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from project_paths import resolve_project_path  # noqa: E402

SUITES = {
    "command-a-03-2025": "outputs/generation_suite",
    "gemma4:31b": "outputs/generation_suite_ollama",
}
CONDITIONS = ("PC1", "PC2", "PC3")


def case_rates():
    """Map (backend, case, condition) to adequacy in percentage points."""
    totals = {}
    for backend, suite in SUITES.items():
        root = resolve_project_path(suite)
        pattern = os.path.join(str(root), "CG*", "PC*", "run_*", "summary.jsonl")
        for path in glob.glob(pattern):
            parts = path.split(os.sep)
            case, condition = parts[-4], parts[-3]
            with open(path, encoding="utf-8-sig") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    row = json.loads(line)
                    if not row["schema_valid"]:
                        continue
                    key = (backend, case, condition)
                    cands, adeq = totals.get(key, (0, 0))
                    totals[key] = (cands + row["candidate_count"],
                                   adeq + row["adequate_count"])
    return {k: (100.0 * a / c if c else 0.0) for k, (c, a) in totals.items()}


def paired_report(rates, units, a, b):
    from scipy import stats

    diffs = [rates[(bk, cs, b)] - rates[(bk, cs, a)] for bk, cs in units]
    mean, sd = st.mean(diffs), st.stdev(diffs)
    t, p_t = stats.ttest_rel(
        [rates[(bk, cs, b)] for bk, cs in units],
        [rates[(bk, cs, a)] for bk, cs in units],
    )
    try:
        _, p_w = stats.wilcoxon(diffs)
    except ValueError:
        p_w = 1.0
    return {
        "contrast": f"{b} - {a}",
        "n": len(diffs),
        "mean_diff_pp": mean,
        "sd_pp": sd,
        "t": float(t),
        "df": len(diffs) - 1,
        "p_t": float(p_t),
        "p_wilcoxon": float(p_w),
        "cohen_dz": mean / sd if sd else float("nan"),
        "improves": sum(1 for d in diffs if d > 0),
        "worsens": sum(1 for d in diffs if d < 0),
        "unchanged": sum(1 for d in diffs if d == 0),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", default=None)
    args = parser.parse_args()

    from scipy import stats

    rates = case_rates()
    cases = sorted({k[1] for k in rates})
    backends = list(SUITES)
    units = [(b, c) for b in backends for c in cases]

    out = {"n_units": len(units), "contrasts": [], "condition_means": {}}

    print(f"unit of analysis: case x backend, n = {len(units)}\n")
    print("case-level adequacy (%), schema-valid runs only")
    header = f"{'backend':20s} {'case':42s} " + " ".join(f"{c:>7s}" for c in CONDITIONS)
    print(header)
    for b, c in units:
        row = " ".join(f"{rates[(b, c, cond)]:7.1f}" for cond in CONDITIONS)
        print(f"{b:20s} {c:42s} {row}")

    for cond in CONDITIONS:
        vals = [rates[(b, c, cond)] for b, c in units]
        out["condition_means"][cond] = {"mean": st.mean(vals), "sd": st.stdev(vals)}

    print("\npaired contrasts over the twelve units")
    for a, b in (("PC1", "PC3"), ("PC1", "PC2"), ("PC2", "PC3")):
        r = paired_report(rates, units, a, b)
        out["contrasts"].append(r)
        print(f"  {r['contrast']}: mean {r['mean_diff_pp']:+.1f} pp, "
              f"sd {r['sd_pp']:.1f}, t({r['df']}) = {r['t']:.2f}, "
              f"p = {r['p_t']:.2f}, Wilcoxon p = {r['p_wilcoxon']:.2f}, "
              f"d_z = {r['cohen_dz']:.2f} "
              f"[+{r['improves']} / -{r['worsens']} / ={r['unchanged']}]")

    chi2, p_fr = stats.friedmanchisquare(
        *[[rates[(b, c, cond)] for b, c in units] for cond in CONDITIONS])
    out["friedman"] = {"chi2": float(chi2), "df": 2, "p": float(p_fr)}
    print(f"\nFriedman across the three conditions: chi2(2) = {chi2:.2f}, p = {p_fr:.3f}")

    g1 = [rates[(backends[0], c, cond)] for c in cases for cond in CONDITIONS]
    g2 = [rates[(backends[1], c, cond)] for c in cases for cond in CONDITIONS]
    u, p_u = stats.mannwhitneyu(g1, g2, alternative="two-sided")
    n1, n2 = len(g1), len(g2)
    u_min = min(u, n1 * n2 - u)
    rank_biserial = 1.0 - 2.0 * u_min / (n1 * n2)
    out["backend"] = {
        "n_per_group": n1,
        "median_a": st.median(g1), "median_b": st.median(g2),
        "mean_a": st.mean(g1), "mean_b": st.mean(g2),
        "U": float(u_min), "p": float(p_u),
        "rank_biserial": rank_biserial,
    }
    print(f"\nbackend contrast over the eighteen case-by-condition cells of each model")
    print(f"  medians {st.median(g1):.1f} and {st.median(g2):.1f}, "
          f"means {st.mean(g1):.1f} and {st.mean(g2):.1f}")
    print(f"  Mann-Whitney U = {u_min:.1f}, p = {p_u:.2g}, "
          f"rank-biserial correlation = {rank_biserial:.2f}")

    # Two-sided 95% Clopper-Pearson interval for six successes in six trials.
    lo = 0.0
    hi = 1.0
    try:
        from scipy.stats import beta
        lo = 0.0
        lo = beta.ppf(0.025, 6, 1)
        hi = 1.0
        out["validation_clopper_pearson"] = {"k": 6, "n": 6, "lo": float(lo), "hi": hi}
        print(f"\nvalidation benchmark 6/6: exact Clopper-Pearson 95% interval "
              f"[{lo:.3f}, {hi:.3f}]")
    except Exception:  # noqa: BLE001
        pass

    if args.json:
        p = resolve_project_path(args.json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(f"\nwritten: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
