"""Rescore stored baseline responses and compare per-run results without calling a model."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark.baseline_scoring import score_baseline_output, to_row
from project_paths import resolve_project_path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_baseline_suite import _probe_expressible  # noqa: E402

COMPARED = ["parsed", "candidate_count", "structural_count",
            "expressible_count", "adequate_count"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite-dir", default="outputs/baseline_suite")
    parser.add_argument("--out", default="results/rescore_baseline_suite.jsonl")
    args = parser.parse_args()

    suite_dir = resolve_project_path(args.suite_dir)
    out_path = resolve_project_path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    stored_rows: Dict[str, Dict[str, Any]] = {}
    summary_path = suite_dir / "baseline_summary.jsonl"
    with summary_path.open(encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                row = json.loads(line)
                stored_rows[row.get("run_id", "")] = row

    rows: List[Dict[str, Any]] = []
    diffs = 0
    n = 0

    for case_dir in sorted(p for p in suite_dir.iterdir() if p.is_dir()):
        for run_dir in sorted((p for p in case_dir.iterdir() if p.is_dir()),
                              key=lambda p: int(p.name.rsplit("_", 1)[-1])):
            raw_files = list(run_dir.glob("*__raw_output.txt"))
            if not raw_files:
                continue
            raw_path = raw_files[0]
            run_id = raw_path.name.replace("__raw_output.txt", "")
            raw = raw_path.read_text(encoding="utf-8")

            score = score_baseline_output(case_dir.name, raw)
            new_row = to_row(score)
            new_row["adequate_count"] = (
                _probe_expressible(case_dir.name, run_id, score) if score.parsed else 0
            )

            stored = stored_rows.get(run_id, {})
            changed = {
                f: {"stored": stored.get(f), "rescored": new_row.get(f)}
                for f in COMPARED
                if f in stored and stored.get(f) != new_row.get(f)
            }
            n += 1
            if changed:
                diffs += 1
            rows.append({
                "run_id": run_id,
                "case_id": case_dir.name,
                "rescored": {f: new_row.get(f) for f in COMPARED},
                "stored": {f: stored.get(f) for f in COMPARED},
                "changed": changed,
            })
            print(f"[{n:3d}] {run_id:55s} cands={new_row['candidate_count']} "
                  f"struct={new_row['structural_count']} "
                  f"expr={new_row['expressible_count']} "
                  f"adeq={new_row['adequate_count']}  "
                  f"{'DIFF' if changed else 'same'}")

    with out_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    tot = lambda key, src: sum((r[src][key] or 0) for r in rows)  # noqa: E731
    print("\n=== totals ===")
    for key in ("candidate_count", "structural_count", "expressible_count", "adequate_count"):
        print(f"  {key:18s} stored {tot(key,'stored'):5d}   rescored {tot(key,'rescored'):5d}")
    print(f"\nruns re-scored: {n}   runs with any difference: {diffs}")
    print(f"written: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
