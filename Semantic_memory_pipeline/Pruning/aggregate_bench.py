"""Aggregate reasoning-time repetitions by ontology and compute ratios of mean times."""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent

REASON = re.compile(r"REASONER BENCHMARK \(HermiT\):\s*\nTime: ([0-9.]+) seconds")
LOAD = re.compile(r"LOAD TIME:\s*\n([0-9.]+) seconds")
AXIOMS = re.compile(r"Estimated axioms: (\d+)")

ORDER = ["MO", "T_op", "STAR", "TOP", "RANDOM", "RANDOMAX", "STRUCT"]

LABEL = {
    "MO": "MO (merged ontology)",
    "T_op": "T_op = BOT module",
    "STAR": "STAR module",
    "TOP": "TOP module",
    "RANDOM": "RANDOM (signature-cut control)",
    "RANDOMAX": "RANDOMAX (axiom-matched control)",
    "STRUCT": "structural enrichment variant",
}


def parse(path: Path):
    text = path.read_text(encoding="utf-8")
    m = REASON.search(text)
    if not m:
        raise SystemExit(f"sin tiempo de razonamiento en {path}")
    out = {"reason": float(m.group(1))}
    m = LOAD.search(text)
    if m:
        out["load"] = float(m.group(1))
    m = AXIOMS.search(text)
    if m:
        out["triples"] = int(m.group(1))
    return out


def describe(values):
    n = len(values)
    mean = st.mean(values)
    sd = st.stdev(values) if n > 1 else 0.0
    return {
        "n": n,
        "mean": mean,
        "sd": sd,
        "min": min(values),
        "max": max(values),
        "cv_pct": (100.0 * sd / mean) if mean else 0.0,
        "sem": (sd / math.sqrt(n)) if n else 0.0,
        "values": values,
    }


def ratio_ci(num, den):
    """Return (mean ratio, propagated standard error)."""
    r = num["mean"] / den["mean"]
    rel = math.sqrt((num["sem"] / num["mean"]) ** 2 + (den["sem"] / den["mean"]) ** 2)
    return r, r * rel


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", default="bench")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    root = HERE / args.dir
    stats = {}
    for name in ORDER:
        files = sorted(root.glob(f"{name}_rep*.txt"),
                       key=lambda p: int(re.search(r"rep(\d+)", p.name).group(1)))
        if not files:
            continue
        rows = [parse(p) for p in files]
        stats[name] = describe([r["reason"] for r in rows])
        stats[name]["triples"] = rows[0].get("triples")

    print(f"{'artefacto':34s} {'n':>2s} {'media':>9s} {'sd':>8s} {'cv':>6s} "
          f"{'min':>9s} {'max':>9s}")
    for name in ORDER:
        if name not in stats:
            continue
        s = stats[name]
        print(f"{LABEL[name]:34s} {s['n']:2d} {s['mean']:9.3f} {s['sd']:8.3f} "
              f"{s['cv_pct']:5.1f}% {s['min']:9.3f} {s['max']:9.3f}")

    print("\ncocientes que publica el paper (media +/- error tipico propagado):")
    pairs = [
        ("MO / T_op", "MO", "T_op"),
        ("TOP / MO", "TOP", "MO"),
        ("T_op / RANDOMAX", "T_op", "RANDOMAX"),
        ("STRUCT / T_op", "STRUCT", "T_op"),
    ]
    ratios = {}
    for label, a, b in pairs:
        if a in stats and b in stats:
            r, err = ratio_ci(stats[a], stats[b])
            ratios[label] = {"ratio": r, "err": err}
            print(f"  {label:18s} {r:8.2f}x  +/- {err:.2f}")

    if "MO" in stats and "T_op" in stats:
        red = 100.0 * (stats["MO"]["mean"] - stats["T_op"]["mean"]) / stats["MO"]["mean"]
        print(f"\n  reduccion MO -> T_op: {red:.2f}%")

    if args.json:
        out = HERE / args.json
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"stats": stats, "ratios": ratios}, indent=2),
                       encoding="utf-8")
        print(f"\nescrito {out}")


if __name__ == "__main__":
    main()
