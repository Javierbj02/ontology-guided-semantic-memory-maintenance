"""Rescore stored baseline proposals after symbol relinking and mapping unresolved event classes to DUL.Event."""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark.baseline_scoring import score_baseline_output, vocabulary
from benchmark.case_context import get_case_context
from benchmark.compiler import CompiledCandidate
from benchmark.policy import HYPOTHESIS_TAG
from benchmark.scenario_registry import get_case_config
from benchmark.validator_probe import run_validator_probe
from project_paths import resolve_project_path
from validator.runtime import Step

GENERIC_EVENT_CLASS = "DUL.Event"

# Generic type tokens cannot identify an entity on their own.
STRUCTURAL_TOKENS = {
    "physical", "object", "physicalobject", "place", "physicalplace",
    "agent", "entity", "thing", "event", "action", "task", "eventtype",
}


def _local(name: str) -> str:
    return str(name).rsplit("#", 1)[-1].rsplit("/", 1)[-1].split(".")[-1]


def _normalise(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", _local(name).lower())


def _tokens(name: str) -> Set[str]:
    local = _local(name)
    parts = re.split(r"[_\-\s]+", local)
    out: Set[str] = set()
    for part in parts:
        for tok in re.findall(r"[A-Z]+(?![a-z])|[A-Z][a-z]+|[a-z]+|\d+", part):
            tok = tok.lower()
            if tok.isdigit() or tok in STRUCTURAL_TOKENS or len(tok) < 3:
                continue
            out.add(tok)
    return out


def build_linker(known: Set[str]):
    by_norm = {_normalise(k): k for k in known}
    by_tokens = {k: _tokens(k) for k in known}

    def link(symbol: str) -> Optional[str]:
        if _local(symbol) in known:
            return _local(symbol)
        norm = _normalise(symbol)
        if norm in by_norm:
            return by_norm[norm]
        toks = _tokens(symbol)
        if not toks:
            return None
        scored = [(len(toks & t), k) for k, t in by_tokens.items() if toks & t]
        if not scored:
            return None
        best = max(s for s, _ in scored)
        winners = [k for s, k in scored if s == best]
        return winners[0] if len(winners) == 1 else None

    return link


def relink_candidate(cand, link) -> Tuple[Optional[List[str]], Optional[str], List[str]]:
    """Return (participants, location, unresolved) after relinking."""
    unresolved: List[str] = []
    participants: List[str] = []
    for p in cand.participants:
        linked = link(p)
        if linked is None:
            unresolved.append(f"participant:{p}")
        else:
            participants.append(linked)
    location = None
    if cand.location:
        location = link(cand.location)
        if location is None:
            unresolved.append(f"location:{cand.location}")
    if not participants:
        unresolved.append("participants:empty")
    return participants, location, unresolved


def probe_adequate(case_id: str, run_id: str, rank: int,
                   participants: List[str], location: Optional[str],
                   event_type: Optional[str]) -> bool:
    cfg = get_case_config(case_id)
    event_id = f"RelinkedBaselineEvent_{run_id}_R{rank}"
    event_type = _local(event_type or "EventType_BaselineProposal")
    asserts = [(event_id, "SOMA.isOccurrenceOf", event_type)]
    asserts += [(event_id, "DUL.hasParticipant", p) for p in sorted(set(participants))]
    if location:
        asserts.append((event_id, "DUL.hasLocation", location))
    step = Step(
        name=f"RELINK_{run_id}_R{rank}",
        types=[(event_id, GENERIC_EVENT_CLASS), (event_type, "SOMA.EventType")],
        asserts=asserts,
        retracts=[], updates=[], tags=[HYPOTHESIS_TAG], deletes=[],
    )
    compiled = CompiledCandidate(case_id=case_id, rank=rank, event_id=event_id,
                                 step_name=step.name, step=step)
    try:
        return bool(run_validator_probe(cfg, compiled).adequate)
    except Exception:  # noqa: BLE001
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite-dir", default="outputs/baseline_suite")
    parser.add_argument("--out", default="results/baseline_relinked.json")
    args = parser.parse_args()

    suite_dir = resolve_project_path(args.suite_dir)
    out_path = resolve_project_path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    n_cand = n_expr = n_adeq = 0
    sym_total = sym_linked = 0
    by_kind = collections.Counter()
    by_kind_linked = collections.Counter()
    symbol_freq: Dict[str, int] = collections.Counter()
    symbol_linked: Dict[str, int] = collections.Counter()
    per_run = []

    for case_dir in sorted(p for p in suite_dir.iterdir() if p.is_dir()):
        case_id = case_dir.name
        # Match the same scene entities and TBox vocabulary used by baseline_scoring.
        known = set(get_case_context(case_id).known_entities)
        link = build_linker(known | set(vocabulary()))

        for run_dir in sorted((p for p in case_dir.iterdir() if p.is_dir()),
                              key=lambda p: int(p.name.rsplit("_", 1)[-1])):
            raw_files = list(run_dir.glob("*__raw_output.txt"))
            if not raw_files:
                continue
            run_id = raw_files[0].name.replace("__raw_output.txt", "")
            score = score_baseline_output(case_id, raw_files[0].read_text(encoding="utf-8"))
            if not score.parsed:
                continue

            for cand in score.candidates:
                n_cand += 1
                if not cand.structural:
                    continue

                for u in cand.unresolved:
                    kind, _, sym = u.partition(":")
                    sym_total += 1
                    by_kind[kind] += 1
                    symbol_freq[_local(sym)] += 1
                    if link(sym) is not None:
                        sym_linked += 1
                        by_kind_linked[kind] += 1
                        symbol_linked[_local(sym)] += 1

                participants, location, unresolved = relink_candidate(cand, link)
                expressible = not unresolved
                adequate = False
                if expressible:
                    n_expr += 1
                    adequate = probe_adequate(case_id, run_id, cand.rank,
                                              participants, location, cand.event_type)
                    if adequate:
                        n_adeq += 1
                per_run.append({
                    "run_id": run_id, "case_id": case_id, "rank": cand.rank,
                    "participants": participants, "location": location,
                    "expressible_after_relinking": expressible,
                    "adequate_after_relinking": adequate,
                    "still_unresolved": unresolved,
                })

    pct = lambda a, b: (100.0 * a / b) if b else 0.0  # noqa: E731
    summary = {
        "suite_dir": (suite_dir.relative_to(PROJECT_ROOT).as_posix()
                      if suite_dir.is_relative_to(PROJECT_ROOT) else str(suite_dir)),
        "candidates": n_cand,
        "expressible_after_relinking": n_expr,
        "expressible_pct": round(pct(n_expr, n_cand), 1),
        "adequate_after_relinking": n_adeq,
        "adequate_pct": round(pct(n_adeq, n_cand), 1),
        "unresolved_symbol_occurrences": sym_total,
        "recovered_symbol_occurrences": sym_linked,
        "symbol_recovery_pct": round(pct(sym_linked, sym_total), 1),
        "by_kind": {k: {"total": by_kind[k], "recovered": by_kind_linked[k],
                        "pct": round(pct(by_kind_linked[k], by_kind[k]), 1)}
                    for k in sorted(by_kind)},
        "never_linked_top": [
            {"symbol": s, "occurrences": c, "recovered": symbol_linked[s]}
            for s, c in symbol_freq.most_common(15)
        ],
    }

    out_path.write_text(json.dumps({"summary": summary, "candidates": per_run},
                                   indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nwritten: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
