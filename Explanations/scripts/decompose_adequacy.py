"""Rescore stored proposals by adequacy conjunct and distractor location, with paired tests by case and backend."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark.case_context import get_case_context
from benchmark.experiment_runner import run_generation_experiment
from project_paths import resolve_project_path

try:
    from scipy import stats as _stats
except ImportError:                                   # pragma: no cover
    _stats = None


# suite directory -> (family, backend label, case-directory prefix)
SUITES: Dict[str, Tuple[str, str, str]] = {
    "outputs/generation_suite":                    ("object_loss", "command-a-03-2025", "CG"),
    "outputs/generation_suite_ollama":             ("object_loss", "gemma4:31b-cloud", "CG"),
    "outputs/generation_suite_task_failure":       ("task_failure", "command-a-03-2025", "WG"),
    "outputs/generation_suite_task_failure_ollama": ("task_failure", "gemma4:31b-cloud", "WG"),
}

CONJUNCTS = ("temporal", "spatial", "participant")

AFFECTED = "PhysicalObject_Medicine1"
PLACE_PREFIX = "PhysicalPlace_"


def _location_closure(case_id: str, start: str) -> set:
    ctx = get_case_context(case_id)
    edges: Dict[str, List[str]] = defaultdict(list)
    for s, p, o in ctx.known_triples:
        if p.rsplit(".", 1)[-1] == "hasLocation":
            edges[s].append(o)
    seen, frontier = set(), [start]
    while frontier:
        cur = frontier.pop()
        if cur in seen:
            continue
        seen.add(cur)
        frontier.extend(edges.get(cur, []))
    return seen


def distractor_places(case_id: str) -> set:
    """Return named places outside the affected location chain, or an empty set if no chain is available."""
    ctx = get_case_context(case_id)
    start = None
    for s, p, o in ctx.known_triples:
        if s == AFFECTED and p.rsplit(".", 1)[-1] == "hasLocation":
            start = o
            break
    if start is None:
        return set()
    ok = _location_closure(case_id, start)
    return {e for e in ctx.known_entities
            if e.startswith(PLACE_PREFIX) and e not in ok}


def _iter_runs(suite_dir: Path, prefix: str, limit: int):
    for case_dir in sorted(p for p in suite_dir.iterdir() if p.is_dir()):
        if not case_dir.name.startswith(prefix):
            continue
        for cond_dir in sorted(p for p in case_dir.iterdir() if p.is_dir()):
            run_dirs = sorted(
                (p for p in cond_dir.iterdir() if p.is_dir()),
                key=lambda p: int(p.name.rsplit("_", 1)[-1]),
            )
            if limit:
                run_dirs = run_dirs[:limit]
            for run_dir in run_dirs:
                raw = list(run_dir.glob("*__raw_output.txt"))
                if raw:
                    yield case_dir.name, cond_dir.name, run_dir, raw[0]


def _compiled_facts(compiled) -> Tuple[Optional[str], List[str], Optional[str]]:
    step = getattr(compiled, "step", None)
    step = step if isinstance(step, dict) else (step.__dict__ if step else {})
    loc, parts, etype = None, [], None
    for t in step.get("types", []) or []:
        if len(t) == 2 and str(t[1]).endswith("EventType"):
            etype = t[0]
    for a in step.get("asserts", []) or []:
        if len(a) != 3:
            continue
        _, p, o = a
        tail = p.rsplit(".", 1)[-1]
        if tail == "hasParticipant":
            parts.append(o)
        elif tail == "hasLocation":
            loc = o
    return loc, parts, etype


def collect(limit: int, families: Optional[set]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for suite_rel, (family, backend, prefix) in SUITES.items():
        if families and family not in families:
            continue
        suite_dir = resolve_project_path(suite_rel)
        if not suite_dir.exists():
            print(f"  [skip] {suite_rel} not found")
            continue
        n_runs = 0
        for case_id, condition, run_dir, raw_path in _iter_runs(suite_dir, prefix, limit):
            result = run_generation_experiment(raw_path.read_text(encoding="utf-8"))
            n_runs += 1
            if not result.schema_valid:
                continue
            for cand in result.candidate_results:
                compiled = cand.compiled_candidate
                probe = cand.probe_result
                event_id = getattr(compiled, "event_id", None)
                trace = (getattr(probe, "raw_result", {}) or {}).get("gate_trace") or []
                own = [e for e in trace if e.get("event") == event_id]
                conj = {}
                for e in own:
                    c = e.get("adequacy_conjuncts")
                    if c:
                        conj = c
                        break
                loc, parts, etype = _compiled_facts(compiled)
                rows.append({
                    "family": family,
                    "backend": backend,
                    "case_id": case_id,
                    "condition": condition,
                    "run": run_dir.name,
                    "rank": getattr(compiled, "rank", None),
                    "event_id": event_id,
                    "event_type": etype,
                    "location": loc,
                    "participants": parts,
                    "adequate": bool(getattr(probe, "adequate", False)),
                    "licensed_pattern": bool(getattr(probe, "licensed_pattern", False)),
                    "conjuncts": {k: conj.get(k) for k in CONJUNCTS},
                    "hit_distractor": loc in distractor_places(case_id) if loc else False,
                    "has_distractor": bool(distractor_places(case_id)),
                })
        print(f"  {suite_rel}: {n_runs} runs read, "
              f"{sum(1 for r in rows if r['backend'] == backend and r['family'] == family)} "
              f"candidates so far")
    return rows


def _rate(rows, pred) -> Optional[float]:
    sel = [r for r in rows if pred(r) is not None]
    if not sel:
        return None
    return 100.0 * sum(1 for r in sel if pred(r)) / len(sel)


def paired(cells: Dict[Tuple[str, str, str], List[dict]], metric, label,
           case_filter=None) -> Optional[dict]:
    """Compare PC3-PC1 and PC2-PC1 using case-by-backend pairs."""
    units = []
    keys = {(b, c) for (b, c, _) in cells}
    for backend, case in sorted(keys):
        if case_filter and not case_filter(case):
            continue
        vals = []
        for cond in ("PC1", "PC2", "PC3"):
            rows = cells.get((backend, case, cond), [])
            vals.append(_rate(rows, metric) if rows else None)
        if any(v is None for v in vals):
            continue
        units.append((backend, case, *vals))
    if len(units) < 3:
        return None

    out = {"label": label, "n_units": len(units),
           "units": [{"backend": u[0], "case": u[1],
                      "PC1": round(u[2], 1), "PC2": round(u[3], 1),
                      "PC3": round(u[4], 1)} for u in units]}
    a = [u[2] for u in units]
    for name, b in (("PC3-PC1", [u[4] for u in units]),
                    ("PC2-PC1", [u[3] for u in units])):
        d = [y - x for x, y in zip(a, b)]
        m = statistics.mean(d)
        sd = statistics.stdev(d) if len(d) > 1 else 0.0
        entry = {"mean_pp": round(m, 1), "sd": round(sd, 1),
                 "improved": sum(1 for x in d if x > 0),
                 "worsened": sum(1 for x in d if x < 0),
                 "unchanged": sum(1 for x in d if x == 0),
                 "d_z": round(m / sd, 2) if sd else None}
        if _stats is not None and sd:
            t, p = _stats.ttest_rel(b, a)
            entry["t"] = round(float(t), 2)
            entry["p"] = round(float(p), 4)
            try:
                entry["wilcoxon_p"] = round(float(_stats.wilcoxon(b, a)[1]), 4)
            except ValueError:
                entry["wilcoxon_p"] = None
        out[name] = entry
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--families", nargs="*", default=None,
                    choices=["object_loss", "task_failure"])
    ap.add_argument("--limit", type=int, default=0,
                    help="Max runs per case/condition. 0 means all.")
    ap.add_argument("--out", default="results/adequacy_decomposition")
    args = ap.parse_args()

    print("reading suites (no API calls)")
    rows = collect(args.limit, set(args.families) if args.families else None)
    if not rows:
        print("no candidates collected")
        return 1

    out_base = resolve_project_path(args.out)
    out_base.parent.mkdir(parents=True, exist_ok=True)
    with out_base.with_suffix(".jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary: Dict[str, Any] = {"n_candidates": len(rows), "families": {}}

    for family in sorted({r["family"] for r in rows}):
        fam = [r for r in rows if r["family"] == family]
        cells: Dict[Tuple[str, str, str], List[dict]] = defaultdict(list)
        for r in fam:
            cells[(r["backend"], r["case_id"], r["condition"])].append(r)

        print("\n" + "=" * 94)
        print(f"FAMILY: {family}   candidates: {len(fam)}")
        print("=" * 94)

        print("\nconjuncts, pooled over the family")
        applies = {}
        for c in CONJUNCTS:
            declared = [r for r in fam if r["conjuncts"][c] is not None]
            if not declared:
                print(f"  {c:<12} not declared by this family")
                applies[c] = {"declared": False}
                continue
            sat = sum(1 for r in declared if r["conjuncts"][c])
            binds = len(declared) - sat
            print(f"  {c:<12} declared, satisfied {100.0*sat/len(declared):5.1f}% "
                  f"of {len(declared)}  ({'never binds' if binds == 0 else f'rejects {binds}'})")
            applies[c] = {"declared": True, "n": len(declared),
                          "satisfied_pct": round(100.0 * sat / len(declared), 1),
                          "rejections": binds}

        print(f"\n{'backend':<20}{'cond':<6}{'n':>5}"
              + "".join(f"{c:>13}" for c in CONJUNCTS)
              + f"{'adequate':>11}{'distractor':>12}")
        by_cond = {}
        for backend in sorted({r["backend"] for r in fam}):
            for cond in ("PC1", "PC2", "PC3"):
                sel = [r for r in fam if r["backend"] == backend and r["condition"] == cond]
                if not sel:
                    continue
                line = f"{backend:<20}{cond:<6}{len(sel):>5}"
                rec = {"n": len(sel)}
                for c in CONJUNCTS:
                    v = _rate(sel, lambda r, c=c: r["conjuncts"][c])
                    line += f"{'n/a':>13}" if v is None else f"{v:>12.1f}%"
                    rec[c] = None if v is None else round(v, 1)
                adq = _rate(sel, lambda r: r["adequate"]) or 0.0
                dsel = [r for r in sel if r["has_distractor"]]
                dis = (_rate(dsel, lambda r: r["hit_distractor"])
                       if dsel else None)
                line += f"{adq:>10.1f}%"
                line += f"{'n/a':>12}" if dis is None else f"{dis:>11.1f}%"
                rec["adequate"] = round(adq, 1)
                rec["distractor"] = None if dis is None else round(dis, 1)
                by_cond[f"{backend}|{cond}"] = rec
                print(line)

        tests = []
        for c in CONJUNCTS:
            if not applies.get(c, {}).get("declared"):
                continue
            t = paired(cells, lambda r, c=c: r["conjuncts"][c], f"conjunct: {c}")
            if t:
                tests.append(t)
        has_d = {r["case_id"] for r in fam if r["has_distractor"]}
        if has_d:
            t = paired(cells, lambda r: r["hit_distractor"],
                       "distractor-location rate (lower is better)",
                       case_filter=lambda case: case in has_d)
            if t:
                tests.append(t)
        t = paired(cells, lambda r: r["adequate"], "adequacy (the conjunction)")
        if t:
            tests.append(t)

        print("\npaired over case x backend units")
        for t in tests:
            print(f"\n  {t['label']}   n = {t['n_units']}")
            for name in ("PC3-PC1", "PC2-PC1"):
                e = t.get(name)
                if not e:
                    continue
                bits = f"    {name}: {e['mean_pp']:+.1f} pp  sd {e['sd']:.1f}"
                if "t" in e:
                    bits += f"  t = {e['t']:.2f}  p = {e['p']:.4f}"
                    if e.get("wilcoxon_p") is not None:
                        bits += f"  Wilcoxon p = {e['wilcoxon_p']:.4f}"
                if e.get("d_z") is not None:
                    bits += f"  d_z = {e['d_z']:.2f}"
                bits += f"   [+{e['improved']} / -{e['worsened']} / ={e['unchanged']}]"
                print(bits)

        summary["families"][family] = {
            "n_candidates": len(fam),
            "conjuncts_declared": applies,
            "by_backend_condition": by_cond,
            "paired_tests": tests,
            "cases_with_distractor": sorted(has_d),
        }

    with out_base.with_suffix(".json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1, ensure_ascii=False)
    print(f"\nwritten: {out_base.with_suffix('.jsonl')}")
    print(f"written: {out_base.with_suffix('.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
