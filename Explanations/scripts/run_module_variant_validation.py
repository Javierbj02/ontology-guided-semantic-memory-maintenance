"""Benchmark each module variant, then restore and verify the original operational TBox."""

from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

T_OP = PROJECT_ROOT / "data" / "ontologies" / "T_op.owl"

FAMILIES = {
    "object_loss": {
        "module": "src.scenarios.run_causal_validation_benchmark",
        "results": PROJECT_ROOT / "results" / "causal_validation_benchmark.csv",
        "label": "V1-V6",
    },
    "task_failure": {
        "module": "src.scenarios.run_task_failure_benchmark",
        "results": PROJECT_ROOT / "results" / "task_failure_benchmark.csv",
        "label": "W1-W6",
    },
}

ORDER = ("BOT", "STAR", "TOP", "RANDOM", "RANDOMAX",
         "none", "vocabulary_only", "event_to_event_only",
         "iri_or_label", "iri_label_or_comment", "structural_domain_range")


def digest(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def read_outcomes(results_path: Path) -> tuple[str, str]:
    with results_path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    passes = " ".join(r["Pass"] for r in rows)
    support = rows[0].get("Selected event", "-") if rows else "-"
    return passes, support


def run_family(family: str) -> tuple[str, str, str]:
    """Return (score, passes, selected support) for the installed TBox."""
    spec = FAMILIES[family]
    proc = subprocess.run(
        [sys.executable, "-m", spec["module"]],
        cwd=PROJECT_ROOT, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        return "FAILED", "", (proc.stderr.strip().splitlines() or [""])[-1]
    passes, support = read_outcomes(spec["results"])
    ok = sum(1 for p in passes.split() if p == "yes")
    return f"{ok}/6", passes, support


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("variant_dir")
    ap.add_argument("--family", choices=["object_loss", "task_failure", "both"],
                    default="object_loss")
    args = ap.parse_args()

    variant_dir = Path(args.variant_dir).resolve()
    if not variant_dir.is_dir():
        print(f"Not a directory: {variant_dir}")
        return 1

    families = list(FAMILIES) if args.family == "both" else [args.family]

    backup = T_OP.with_suffix(".owl.backup")
    shutil.copy2(T_OP, backup)
    original = digest(T_OP)
    print(f"operational TBox backed up ({original})")

    results = []
    try:
        found = sorted(p.stem[len("T_op_"):] for p in variant_dir.glob("T_op_*.owl"))
        names = [n for n in ORDER if n in found] + [n for n in found if n not in ORDER]
        if not names:
            print(f"No T_op_*.owl in {variant_dir}")
        for name in names:
            shutil.copy2(variant_dir / f"T_op_{name}.owl", T_OP)
            row = {"variant": name}
            for family in families:
                score, passes, support = run_family(family)
                row[family] = (score, passes, support)
                print(f"  {name:<24s} {FAMILIES[family]['label']}: {score}"
                      f"   [{passes}]   support={support}")
            results.append(row)
    finally:
        shutil.copy2(backup, T_OP)
        restored = digest(T_OP)
        backup.unlink()
        print(f"operational TBox restored ({restored})")
        if restored != original:
            print("WARNING: the restored file does not match the backup")
            return 2

    # Regenerate result files against the restored TBox.
    for family in families:
        subprocess.run([sys.executable, "-m", FAMILIES[family]["module"]],
                       cwd=PROJECT_ROOT, capture_output=True, text=True)

    print()
    header = f"{'variant':<24}" + "".join(
        f"{FAMILIES[f]['label']:<9}" for f in families) + "selected support"
    print(header)
    for row in results:
        line = f"{row['variant']:<24}"
        for family in families:
            line += f"{row[family][0]:<9}"
        line += row[families[0]][2]
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
