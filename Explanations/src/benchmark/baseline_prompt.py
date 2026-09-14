from __future__ import annotations

from typing import List

from benchmark.case_context import get_case_context
from benchmark.policy import DiscrepancyPolicy, OBJECT_LOSS_POLICY

BASELINE_CONDITION = "PC0"


def _task_instruction(policy: DiscrepancyPolicy) -> str:
    lines = [
        "You are assisting a service robot operating in a hospital. "
        "The robot transports medicine on a tray while moving through the "
        "environment. It has wheels for mobility and does not manipulate the "
        "medicine with arms.",
        "A mission-critical discrepancy has occurred and the stored event "
        "evidence does not support it. Your task is to propose up to 3 "
        "plausible unobserved event hypotheses that could explain it.",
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


def _json_contract() -> str:
    return (
        'Return a single JSON object with keys: "case_id", "condition", "candidates". '
        'Each candidate must contain: "rank", "event_type_label", "participants", '
        '"location", "short_rationale", and "operational_projection". '
        'The operational_projection must contain: "event_class", "event_type", '
        '"participants", and "location". '
        '"event_class" is the kind of occurrence you are proposing and '
        '"event_type" names the mechanism; choose whatever names you consider '
        'appropriate. '
        'Both "participants" and "operational_projection.participants" must list at '
        'least one identifier; neither may be empty. Name the entities involved '
        'however you find clearest. '
        'The "location" field must be a place identifier or null.'
    )


def build_baseline_prompt(case_id: str, policy: DiscrepancyPolicy | None = None) -> str:
    policy = policy or OBJECT_LOSS_POLICY
    case_ctx = get_case_context(case_id)

    sections: List[str] = [
        _task_instruction(policy),
        f"Case ID: {case_ctx.case_id}",
        f"Condition: {BASELINE_CONDITION}",
        f"Case description: {case_ctx.description}",
        _json_contract(),
        "Important:\n"
        "- return JSON only\n"
        "- do not use markdown fences\n"
        "- do not output explanatory text outside JSON\n"
        "- rank candidates from 1 to at most 3\n"
        "- keep short_rationale concise\n"
        "- if the location is unknown, use null\n"
        "- prefer concrete and reproducible situations over abstract labels\n",
    ]
    return "\n\n".join(sections)
