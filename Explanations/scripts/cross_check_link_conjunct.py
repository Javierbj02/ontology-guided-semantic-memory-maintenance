"""Test module variants with C_link disabled, then restore and verify the original TBox."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

T_OP = PROJECT_ROOT / "data" / "ontologies" / "T_op.owl"
VARIANTS = (PROJECT_ROOT.parent / "Semantic_memory_pipeline" / "Pruning"
            / "ontologies" / "enrichment_variants")


def digest(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--variant", default="none")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    src = VARIANTS / f"T_op_{args.variant}.owl"
    if not src.is_file():
        print(f"Not found: {src}")
        return 1

    backup = T_OP.with_suffix(".owl.backup")
    shutil.copy2(T_OP, backup)
    original = digest(T_OP)
    print(f"operational TBox backed up ({original})")

    report = {}
    shutil.copy2(src, T_OP)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from benchmark.policy import OBJECT_LOSS_POLICY, TASK_FAILURE_POLICY
    from sensitivity_sweep import run_benchmark

    try:
        for family, base in (("object_loss", OBJECT_LOSS_POLICY),
                             ("task_failure", TASK_FAILURE_POLICY)):
            with_link = run_benchmark(family, base)
            without_link = run_benchmark(
                family, replace(base, support_requires_link=False))
            report[family] = {"C_link on": with_link, "C_link off": without_link}
            print(f"\n{family}  on the '{args.variant}' TBox")
            print(f"  C_link on : {with_link['score']}   "
                  f"[{' '.join(with_link['passes'])}]")
            print(f"  C_link off: {without_link['score']}   "
                  f"[{' '.join(without_link['passes'])}]")
    finally:
        shutil.copy2(backup, T_OP)
        restored = digest(T_OP)
        backup.unlink()
        print(f"\noperational TBox restored ({restored})")
        if restored != original:
            print("WARNING: the restored file does not match the backup")
            return 2

    if args.out:
        from project_paths import resolve_project_path
        p = resolve_project_path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"variant": args.variant, "families": report},
                                indent=2), encoding="utf-8")
        print(f"written: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
