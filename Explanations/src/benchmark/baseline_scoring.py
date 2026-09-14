from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from rdflib import Graph, OWL, RDF, URIRef

from benchmark.case_context import get_case_context
from project_paths import resolve_project_path

T_OP_PATH = resolve_project_path("data/ontologies/T_op.owl")


@dataclass
class BaselineCandidate:
    rank: int
    event_class: Optional[str]
    event_type: Optional[str]
    participants: List[str]
    location: Optional[str]
    structural: bool = False
    expressible: bool = False
    unresolved: List[str] = field(default_factory=list)


@dataclass
class BaselineRunScore:
    case_id: str
    parsed: bool
    parse_error: Optional[str]
    candidates: List[BaselineCandidate]

    @property
    def structural_count(self) -> int:
        return sum(1 for c in self.candidates if c.structural)

    @property
    def expressible_count(self) -> int:
        return sum(1 for c in self.candidates if c.expressible)


def _local(name: str) -> str:
    return str(name).rsplit("#", 1)[-1].rsplit("/", 1)[-1].split(".")[-1]


def _t_op_vocabulary() -> Set[str]:
    graph = Graph()
    graph.parse(str(T_OP_PATH))
    names = set()
    for s in graph.subjects():
        if isinstance(s, URIRef):
            names.add(_local(s))
    return names


_VOCAB: Optional[Set[str]] = None


def vocabulary() -> Set[str]:
    global _VOCAB
    if _VOCAB is None:
        _VOCAB = _t_op_vocabulary()
    return _VOCAB


def parse_json_object(raw: str) -> Any:
    raw = raw.strip()
    try:
        return json.loads(raw)
    except Exception:
        match = re.search(r"\{.*\}", raw, re.S)
        if not match:
            raise
        return json.loads(match.group(0))


def score_baseline_output(case_id: str, raw: str) -> BaselineRunScore:
    try:
        data = parse_json_object(raw)
    except Exception as exc:  # noqa: BLE001
        return BaselineRunScore(case_id, False, f"{type(exc).__name__}: {exc}", [])

    known = set(get_case_context(case_id).known_entities)
    vocab = vocabulary()

    scored: List[BaselineCandidate] = []
    for item in data.get("candidates") or []:
        proj = item.get("operational_projection") or {}
        participants = [str(p) for p in (proj.get("participants") or [])]
        cand = BaselineCandidate(
            rank=item.get("rank", 0),
            event_class=proj.get("event_class"),
            event_type=proj.get("event_type"),
            participants=participants,
            location=proj.get("location"),
        )
        cand.structural = bool(cand.event_class and cand.event_type and participants)

        if cand.structural:
            unresolved = []
            if _local(cand.event_class) not in vocab:
                unresolved.append(f"event_class:{cand.event_class}")
            for p in participants:
                if _local(p) not in known and _local(p) not in vocab:
                    unresolved.append(f"participant:{p}")
            if cand.location and _local(cand.location) not in known \
                    and _local(cand.location) not in vocab:
                unresolved.append(f"location:{cand.location}")
            cand.unresolved = unresolved
            cand.expressible = not unresolved

        scored.append(cand)

    return BaselineRunScore(case_id, True, None, scored)


def to_row(score: BaselineRunScore) -> Dict[str, Any]:
    return {
        "case_id": score.case_id,
        "condition": "PC0",
        "parsed": score.parsed,
        "parse_error": score.parse_error,
        "candidate_count": len(score.candidates),
        "structural_count": score.structural_count,
        "expressible_count": score.expressible_count,
        "unresolved_symbols": sorted({
            u for c in score.candidates for u in c.unresolved
        }),
    }
