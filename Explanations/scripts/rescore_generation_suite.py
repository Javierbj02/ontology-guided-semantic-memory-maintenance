"""Rescore stored generation responses with the current validator and compare per-run results offline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark.experiment_runner import run_generation_experiment
from benchmark.results_io import experiment_result_summary_row
from project_paths import resolve_project_path


# Compare only fields reproducible offline; exclude API metrics and paths.
COMPARED = [
    "schema_valid",
    "candidate_count",
    "adequate_count",
    "licensed_pattern_count",
    "strict_pass_count",
    "any_strict_pass",
    "any_adequate",
    "top1_status",
    "top1_selected_support_event",
    "distinct_mechanisms",
]


def _read_stored_row(run_dir: Path) -> Optional[Dict[str, Any]]:
    path = run_dir / "summary.jsonl"
    if not path.exists():
        return None
    with path.open(encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                return json.loads(line)
    return None


def _iter_runs(suite_dir: Path, cases, conditions, limit, prefix="CG"):
    for case_dir in sorted(p for p in suite_dir.iterdir() if p.is_dir()):
        if not case_dir.name.startswith(prefix):
            continue
        if cases and case_dir.name not in cases:
            continue
        for cond_dir in sorted(p for p in case_dir.iterdir() if p.is_dir()):
            if conditions and cond_dir.name not in conditions:
                continue
            run_dirs = sorted(
                (p for p in cond_dir.iterdir() if p.is_dir()),
                key=lambda p: int(p.name.rsplit("_", 1)[-1]),
            )
            if limit:
                run_dirs = run_dirs[:limit]
            for run_dir in run_dirs:
                raw_files = list(run_dir.glob("*__raw_output.txt"))
                if not raw_files:
                    continue
                yield case_dir.name, cond_dir.name, run_dir, raw_files[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite-dir", default="outputs/generation_suite")
    parser.add_argument("--out", default="results/rescore_generation_suite.jsonl")
    parser.add_argument("--cases", nargs="*", default=None)
    parser.add_argument("--conditions", nargs="*", default=None)
    parser.add_argument("--limit", type=int, default=0,
                        help="Max runs per case/condition. 0 means all.")
    parser.add_argument("--prefix", default="CG",
                        help="Case-directory prefix: CG for object loss, "
                             "WG for task-execution failure.")
    args = parser.parse_args()

    suite_dir = resolve_project_path(args.suite_dir)
    out_path = resolve_project_path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows: List[Dict[str, Any]] = []
    diffs: List[Dict[str, Any]] = []
    n = 0

    for case_id, condition, run_dir, raw_path in _iter_runs(
        suite_dir, set(args.cases or []), set(args.conditions or []), args.limit,
        args.prefix,
    ):
        raw = raw_path.read_text(encoding="utf-8")
        result = run_generation_experiment(raw)
        new_row = experiment_result_summary_row(result)
        stored = _read_stored_row(run_dir) or {}

        changed = {
            field: {"stored": stored.get(field), "rescored": new_row.get(field)}
            for field in COMPARED
            if field in stored and stored.get(field) != new_row.get(field)
        }

        row = {
            "case_id": case_id,
            "condition": condition,
            "run_dir": str(run_dir),
            "rescored": {f: new_row.get(f) for f in COMPARED},
            "stored": {f: stored.get(f) for f in COMPARED},
            "changed": changed,
        }
        rows.append(row)
        if changed:
            diffs.append(row)
        n += 1
        flag = "DIFF" if changed else "same"
        print(f"[{n:3d}] {case_id:42s} {condition} {run_dir.name:7s} "
              f"schema={new_row.get('schema_valid')} "
              f"cands={new_row.get('candidate_count')} "
              f"adequate={new_row.get('adequate_count')} "
              f"licensed={new_row.get('licensed_pattern_count')}  {flag}")

    with out_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print("\n=== per condition (schema-valid runs only) ===")
    print(f"{'cond':5s} {'stored adeq/cands':>20s} {'rescored adeq/cands':>22s}")
    for cond in ("PC1", "PC2", "PC3"):
        sel = [r for r in rows if r["condition"] == cond]
        sc = sum(r["stored"]["candidate_count"] or 0 for r in sel if r["stored"]["schema_valid"])
        sa = sum(r["stored"]["adequate_count"] or 0 for r in sel if r["stored"]["schema_valid"])
        rc = sum(r["rescored"]["candidate_count"] or 0 for r in sel if r["rescored"]["schema_valid"])
        ra = sum(r["rescored"]["adequate_count"] or 0 for r in sel if r["rescored"]["schema_valid"])
        print(f"{cond:5s} {sa:6d}/{sc:<6d} {100.0*sa/sc if sc else 0:6.1f}% "
              f"{ra:6d}/{rc:<6d} {100.0*ra/rc if rc else 0:6.1f}%")

    print(f"\nruns re-scored: {n}   runs with any difference: {len(diffs)}")
    if diffs:
        print("FIELDS THAT MOVED:")
        fields = {}
        for d in diffs:
            for f in d["changed"]:
                fields[f] = fields.get(f, 0) + 1
        for f, c in sorted(fields.items(), key=lambda kv: -kv[1]):
            print(f"  {f}: {c} runs")
    print(f"\nwritten: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
