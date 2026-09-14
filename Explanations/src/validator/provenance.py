"""Persist assertion provenance and epistemic status in the maintenance ontology."""

from __future__ import annotations

from typing import Any, List, Optional, Tuple

OBSERVED = "observed"
INFERRED = "inferred"
GENERATED = "generated"

PROVISIONAL = "provisional"
CONFIRMED = "confirmed"
RETRACTED = "retracted"

PROVENANCE_VALUES = (OBSERVED, INFERRED, GENERATED)
STATUS_VALUES = (PROVISIONAL, CONFIRMED, RETRACTED)

# Annotation properties belong to maintenance.owl.
PROVENANCE_PROP = "hasAssertionProvenance"
STATUS_PROP = "hasEpistemicStatus"
SOURCE_PROP = "hasProvenanceSource"
SEQUENCE_PROP = "hasSequenceIndex"

MAINTENANCE_ONTOLOGY_IRI = "https://w3id.org/ogwmm/ontologies/maintenance.owl"
MAINTENANCE_ONTOLOGY_PATH = "data/ontologies/maintenance.owl"

# Unannotated scenario individuals default to confirmed observations.
DEFAULT_PROVENANCE = OBSERVED
DEFAULT_STATUS = CONFIRMED


def licenses_support(provenance: Optional[str],
                     status: Optional[str]) -> bool:
    """Reject retracted assertions and generated assertions lacking independent confirmation."""
    prov = DEFAULT_PROVENANCE if provenance is None else provenance
    stat = DEFAULT_STATUS if status is None else status

    if stat == RETRACTED:
        return False
    if prov == GENERATED:
        return stat == CONFIRMED
    return True


def infer(rt: Any, individual: Any, source: Optional[str] = None) -> bool:
    current, _status = read(rt, individual)
    if current is not None:
        return False
    return annotate(rt, individual, INFERRED, CONFIRMED, source=source)


def _prop(rt: Any, local_name: str):
    return getattr(getattr(rt, "ns", None), local_name, None)


def read(rt: Any, individual: Any) -> Tuple[Optional[str], Optional[str]]:
    """Return (provenance, status), using None for missing annotations or vocabulary."""
    prov_prop = _prop(rt, PROVENANCE_PROP)
    stat_prop = _prop(rt, STATUS_PROP)
    if prov_prop is None and stat_prop is None:
        return None, None

    def first(prop):
        if prop is None:
            return None
        try:
            vals = list(getattr(individual, prop.name))
        except AttributeError:
            return None
        return str(vals[0]) if vals else None

    return first(prov_prop), first(stat_prop)


def annotate(rt: Any, individual: Any, provenance: str,
             status: str, source: Optional[str] = None) -> bool:
    """Write provenance and status; return False if the required vocabulary is unavailable."""
    if provenance not in PROVENANCE_VALUES:
        raise ValueError("unknown provenance: %r" % (provenance,))
    if status not in STATUS_VALUES:
        raise ValueError("unknown epistemic status: %r" % (status,))

    prov_prop = _prop(rt, PROVENANCE_PROP)
    stat_prop = _prop(rt, STATUS_PROP)
    if prov_prop is None or stat_prop is None:
        return False

    with rt.onto:
        setattr(individual, prov_prop.name, [provenance])
        setattr(individual, stat_prop.name, [status])
        if source is not None:
            src_prop = _prop(rt, SOURCE_PROP)
            if src_prop is not None:
                setattr(individual, src_prop.name, [source])
    return True


def observe(rt: Any, individual: Any, source: Optional[str] = None) -> bool:
    """Confirm an observation while retaining any existing generated provenance."""
    current, _status = read(rt, individual)
    if current == GENERATED:
        return annotate(rt, individual, GENERATED, CONFIRMED, source=source)
    return annotate(rt, individual, OBSERVED, CONFIRMED, source=source)


def hypothesise(rt: Any, individual: Any, source: Optional[str] = None) -> bool:
    """Mark an unannotated proposal as generated and provisional; preserve existing annotations."""
    current, _status = read(rt, individual)
    if current is not None:
        return False
    return annotate(rt, individual, GENERATED, PROVISIONAL, source=source)


def set_sequence_index(rt: Any, individual: Any, index: int) -> bool:
    seq_prop = _prop(rt, SEQUENCE_PROP)
    if seq_prop is None:
        return False
    with rt.onto:
        setattr(individual, seq_prop.name, [int(index)])
    return True


def sequence_index(rt: Any, individual: Any) -> Optional[int]:
    seq_prop = _prop(rt, SEQUENCE_PROP)
    if seq_prop is None:
        return None
    try:
        vals = list(getattr(individual, seq_prop.name))
    except AttributeError:
        return None
    if not vals:
        return None
    try:
        return int(vals[0])
    except (TypeError, ValueError):
        return None


def max_sequence_index(rt: Any) -> int:
    highest = 0
    for ind in rt.onto.individuals():
        idx = sequence_index(rt, ind)
        if idx is not None and idx > highest:
            highest = idx
    return highest


def _resolve(rt: Any, name: str):
    ind = rt._get_by_local_name(name.split(".")[-1])
    if ind is None:
        raise LookupError("no individual named %r in the memory" % (name,))
    return ind


def set_status(rt: Any, name: str, status: str) -> bool:
    """Record a status change; the caller must obtain independent evidence before confirming."""
    ind = _resolve(rt, name)
    prov, _old = read(rt, ind)
    return annotate(rt, ind, prov or DEFAULT_PROVENANCE, status)


def confirm(rt: Any, name: str) -> bool:
    return set_status(rt, name, CONFIRMED)


def retract(rt: Any, name: str) -> bool:
    return set_status(rt, name, RETRACTED)


def committed_generated_events(rt: Any) -> List[str]:
    prov_prop = _prop(rt, PROVENANCE_PROP)
    if prov_prop is None:
        return []
    out = []
    for ind in rt.onto.individuals():
        prov, _ = read(rt, ind)
        if prov == GENERATED:
            out.append(ind.name)
    return sorted(out)
