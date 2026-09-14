from __future__ import annotations

from typing import List

from benchmark.case_context import get_case_context
from benchmark.policy import DiscrepancyPolicy, OBJECT_LOSS_POLICY
from benchmark.retrieval_context_builder import format_tbox_context
from benchmark.local_graph_context_builder import format_local_graph_context

ALLOWED_CONDITIONS = {"PC1", "PC2", "PC3"}


def _task_instruction(policy: DiscrepancyPolicy) -> str:
    lines = [
        "You are assisting a service robot operating in a hospital. "
        "The robot transports medicine on a tray while moving through the "
        "environment. It has wheels for mobility and does not manipulate the "
        "medicine with arms.",
        "A mission-critical discrepancy has occurred and the stored event "
        "evidence does not support it. Your task is to propose up to 3 "
        "plausible unobserved event hypotheses that could explain it. These "
        "hypotheses may go beyond the currently recorded event history.",
    ]

    observed = policy.observed_patterns()
    if observed:
        rendered = "; ".join(p.render() for p in observed)
        lines.append(
            "The following event patterns are reliably detected by the robot's "
            f"sensing model: {rendered}. An unobserved occurrence of them is "
            "therefore implausible, and they have already been ruled out for this "
            "discrepancy. Propose mechanisms that could plausibly have gone "
            "unobserved instead."
        )

    lines.append(
        "Prefer hypotheses that describe concrete, reproducible situations that "
        "could later be simulated or tested."
    )
    return " ".join(lines)


def _json_contract_summary() -> str:
    return (
        'Return a single JSON object with keys: "case_id", "condition", "candidates". '
        'Each candidate must contain: "rank", "event_type_label", "event_type_source", '
        '"participants", "location", "short_rationale", and "operational_projection". '
        'The operational_projection must contain: "event_class", "event_type", '
        '"participants", and "location". '
        'Both "participants" and "operational_projection.participants" must list '
        'at least one identifier; neither may be empty. '
        '"event_class" must be "DUL.Event" or "DUL.Action". Use "DUL.Action" when an '
        'agent deliberately performs the event, and "DUL.Event" otherwise. '
        '"event_type" must always be provided: a concise EventType-style identifier '
        'naming the mechanism you are proposing. '
        '"event_type_source" must be exactly one of: "T_op" or "inferred". Use "T_op" '
        'only if the identifier appears in the provided ontology context. '
        'The "location" field must be a physical place identifier or null. '
        'Do not use object identifiers, container identifiers, or placeholder strings '
        'like "Unknown" as locations.'
    )


def _symbolic_anchors(case_id: str) -> str:
    """List known identifiers without prescribing reuse, since reuse is measured separately."""
    case_ctx = get_case_context(case_id)
    entities = sorted(case_ctx.known_entities)
    lines = ["Identifiers that exist in the current memory:"]
    lines += [f"- {e}" for e in entities]
    return "\n".join(lines)


def build_prompt(case_id: str, condition: str, policy: DiscrepancyPolicy | None = None) -> str:
    if condition not in ALLOWED_CONDITIONS:
        raise ValueError(
            f"Unsupported condition '{condition}'. Allowed conditions: {sorted(ALLOWED_CONDITIONS)}."
        )

    if policy is None:
        from benchmark.scenario_registry import get_case_config
        try:
            policy = getattr(get_case_config(case_id), "policy", None)
        except KeyError:
            policy = None
    policy = policy or OBJECT_LOSS_POLICY
    case_ctx = get_case_context(case_id)

    sections: List[str] = [
        _task_instruction(policy),
        f"Case ID: {case_ctx.case_id}",
        f"Condition: {condition}",
        f"Case description: {case_ctx.description}",
        _symbolic_anchors(case_id),
        _json_contract_summary(),
    ]

    if condition in {"PC2", "PC3"}:
        sections.append(format_tbox_context(case_id=case_id))

    if condition == "PC3":
        sections.append(format_local_graph_context(case_id))

    sections.append(
        "Important:\n"
        "- return JSON only\n"
        "- do not use markdown fences\n"
        "- do not output explanatory text outside JSON\n"
        "- rank candidates from 1 to at most 3\n"
        "- keep short_rationale concise\n"
        "- do not restrict yourself only to the currently known recorded event history\n"
        "- if the location is unknown, use null\n"
        '- do not use placeholder strings such as "Unknown" as a location value\n'
        "- do not use object or tray identifiers as locations; locations should be physical places\n"
        "- prefer concrete and reproducible situations over abstract labels\n"
        "- do not leave operational_projection.event_type null\n"
    )

    return "\n\n".join(sections)
