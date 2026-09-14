"""Generate ontology-free proposals and score their structure, expressibility and adequacy."""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark.baseline_prompt import BASELINE_CONDITION, build_baseline_prompt
from benchmark.baseline_scoring import score_baseline_output, to_row
from benchmark.case_context import list_active_case_ids
from benchmark.compiler import CompiledCandidate
from benchmark.policy import HYPOTHESIS_TAG
from benchmark.scenario_registry import get_case_config
from benchmark.validator_probe import run_validator_probe
from project_paths import resolve_project_path
from validator.runtime import Step


def _make_generator(provider: str, model: str | None):
    if provider == "ollama":
        from benchmark.ollama_client import OllamaCandidateGenerator, OllamaGenerationConfig
        kwargs = {"model": model} if model else {}
        return OllamaCandidateGenerator(config=OllamaGenerationConfig(**kwargs))
    from benchmark.cohere_client import CohereCandidateGenerator, CohereGenerationConfig
    kwargs = {"model": model} if model else {}
    return CohereCandidateGenerator(config=CohereGenerationConfig(**kwargs))


def _probe_expressible(case_id: str, run_id: str, score) -> int:
    cfg = get_case_config(case_id)
    adequate = 0
    for cand in score.candidates:
        if not cand.expressible:
            continue
        event_id = f"BaselineEvent_{run_id}_R{cand.rank}"
        asserts = [(event_id, "SOMA.isOccurrenceOf", cand.event_type)]
        asserts += [(event_id, "DUL.hasParticipant", p) for p in sorted(cand.participants)]
        if cand.location:
            asserts.append((event_id, "DUL.hasLocation", cand.location))
        step = Step(
            name=f"BASE_{run_id}_R{cand.rank}",
            types=[(event_id, cand.event_class), (cand.event_type, "SOMA.EventType")],
            asserts=asserts,
            retracts=[], updates=[], tags=[HYPOTHESIS_TAG], deletes=[],
        )
        compiled = CompiledCandidate(case_id=case_id, rank=cand.rank,
                                     event_id=event_id, step_name=step.name, step=step)
        try:
            result = run_validator_probe(cfg, compiled)
        except Exception:  # noqa: BLE001
            continue
        if result.adequate:
            adequate += 1
    return adequate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["cohere", "ollama"], default="cohere")
    parser.add_argument("--model", default=None)
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--sleep-s", type=float, default=0.0)
    parser.add_argument("--output-dir", default="outputs/baseline_suite")
    args = parser.parse_args()

    out_root = resolve_project_path(args.output_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    summary_path = out_root / "baseline_summary.jsonl"
    manifest_path = out_root / "baseline_manifest.json"

    generator = _make_generator(args.provider, args.model)
    case_ids = list_active_case_ids()

    manifest_path.write_text(json.dumps({
        "case_ids": case_ids,
        "condition": BASELINE_CONDITION,
        "runs_per_case": args.runs,
        "provider": args.provider,
        "model": generator.config.model,
        "temperature": generator.config.temperature,
    }, indent=2), encoding="utf-8")

    print(f"provider: {args.provider} | model: {generator.config.model} | "
          f"temperature: {generator.config.temperature}")
    total = len(case_ids) * args.runs
    done = 0

    with summary_path.open("a", encoding="utf-8") as summary:
        for case_id in case_ids:
            for run_index in range(1, args.runs + 1):
                done += 1
                run_id = f"{case_id}__{BASELINE_CONDITION}__run{run_index}"
                print(f"[{done}/{total}] {run_id}")

                run_dir = out_root / case_id / f"run_{run_index}"
                run_dir.mkdir(parents=True, exist_ok=True)
                prompt = build_baseline_prompt(case_id)
                (run_dir / f"{run_id}__prompt.txt").write_text(prompt, encoding="utf-8")

                try:
                    raw = generator.generate_raw_json_text(prompt)
                except Exception as exc:  # noqa: BLE001
                    print(f"  FAILED: {exc!r}")
                    summary.write(json.dumps({
                        "run_id": run_id, "case_id": case_id, "condition": BASELINE_CONDITION,
                        "run_index": run_index, "error": repr(exc),
                    }) + "\n")
                    continue

                (run_dir / f"{run_id}__raw_output.txt").write_text(raw, encoding="utf-8")
                score = score_baseline_output(case_id, raw)
                adequate = _probe_expressible(case_id, run_id, score) if score.parsed else 0

                row = to_row(score)
                row.update({
                    "run_id": run_id, "run_index": run_index,
                    "adequate_count": adequate,
                    "provider": args.provider, "model": generator.config.model,
                })
                metrics = getattr(generator, "last_metrics", None)
                if metrics is not None:
                    row["api_latency_s"] = asdict(metrics).get("api_latency_s")
                summary.write(json.dumps(row, ensure_ascii=False) + "\n")
                (run_dir / f"{run_id}__score.json").write_text(
                    json.dumps({"row": row,
                                "candidates": [asdict(c) for c in score.candidates]},
                               indent=2, ensure_ascii=False), encoding="utf-8")

                print(f"  candidates={row['candidate_count']} "
                      f"structural={row['structural_count']} "
                      f"expressible={row['expressible_count']} adequate={adequate}")

                if args.sleep_s > 0:
                    time.sleep(args.sleep_s)

    print(f"\nsummary: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
