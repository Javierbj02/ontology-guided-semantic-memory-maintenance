"""Measure V1 validation cost with distractor events and bounded or unbounded candidate windows."""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark.policy import OBJECT_LOSS_POLICY
from project_paths import resolve_project_path
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_observed_loss_step,
)
from validator.runtime import ExperimentConfig, Step, run_experiment

SIZES = [0, 10, 50, 100, 250, 500]
OUT_PATH = "results/abox_scaling.json"


def padding(n: int, hard: bool = False):
    """Create distractors rejected on participants, or on location when hard=True."""
    tipos = []
    asserts = []
    pasos = []
    for i in range(n):
        obj = "PhysicalObject_Filler%d" % i
        place = "PhysicalPlace_Filler%d" % i
        act = "Action_Filler%d" % i
        task = "Task_Filler%d" % i
        tipos.append((obj, "DUL.PhysicalObject"))
        tipos.append((place, "DUL.PhysicalPlace"))
        tipos.append((task, "SOMA.Task"))
        asserts.append((obj, "DUL.hasLocation", place))
        participantes = [(act, "DUL.hasParticipant", obj)]
        if hard:
            participantes.append(
                (act, "DUL.hasParticipant", "PhysicalObject_Medicine1"))
        pasos.append(Step(
            name="Filler_%d" % i,
            types=[(act, "DUL.Action")],
            asserts=participantes + [
                (act, "DUL.executesTask", task),
                (act, "DUL.hasLocation", place),
            ],
        ))
    return tipos, asserts, pasos


def build_cfg(n: int, window: int, hard: bool = False):
    tipos, asserts, pasos = padding(n, hard)
    steps = build_common_prefix(extra_types=tipos, extra_asserts=asserts)
    steps = steps + pasos + [
        Step(
            name="Nurse_takes_medicine",
            types=[("Action_TakeMedicine", "DUL.Action")],
            asserts=[
                ("Action_TakeMedicine", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_TakeMedicine", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_TakeMedicine", "DUL.hasParticipant",
                 "PhysicalObject_Medicine1"),
                ("Action_TakeMedicine", "DUL.executesTask", "Task_TakeMedicine"),
            ],
        ),
        build_observed_loss_step(),
    ]
    cfg = ExperimentConfig(
        ontology_path="data/ontologies/T_op.owl",
        steps=steps,
        enable_reasoner=False,
        policy=replace(OBJECT_LOSS_POLICY, candidate_window=window),
    )
    cfg.scenario_id = "scaling_n%d_w%s%s" % (n, window, "_hard" if hard else "")
    return cfg


def abox_size(n: int, hard: bool):
    cfg = build_cfg(n, 2, hard)
    individuos = set()
    aserciones = 0
    for step in cfg.steps:
        for nombre, _clase in step.types or []:
            individuos.add(nombre)
        for triple in (step.asserts or []):
            individuos.add(triple[0])
            aserciones += 1
        aserciones += len(step.updates or [])
    return len(individuos), aserciones


def validation_seconds(result):
    for label, dt in result.get("timing", []):
        if "Observed_loss_of_medicine" in label:
            return dt
    return float("nan")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=OUT_PATH)
    parser.add_argument("--sizes", nargs="*", type=int, default=SIZES)
    parser.add_argument("--hard", action="store_true",
                        help="distractors that also involve the affected object")
    parser.add_argument("--reps", type=int, default=1,
                        help="repetitions, to get above the timer resolution")
    args = parser.parse_args()

    import contextlib
    import io as _io

    rows = []
    real = sys.stdout
    for n in args.sizes:
        for etiqueta, window in (("deployed (w=2)", 2), ("no bound", -1)):
            buf = _io.StringIO()
            tiempos = []
            for _ in range(args.reps):
                t0 = time.time()
                with contextlib.redirect_stdout(buf):
                    result = run_experiment(build_cfg(n, window, args.hard))
                tiempos.append(time.time() - t0)
            total = min(tiempos)
            support = (result["explanations"][0].event_name
                       if result.get("explanations") else "-")
            inds, asserts = abox_size(n, args.hard)
            rows.append({
                "padding_events": n,
                "individuals": inds,
                "assertions": asserts,
                "distractors": "hard" if args.hard else "easy",
                "window": etiqueta,
                "status": result["status"],
                "support": support,
                "validation_step_s": round(validation_seconds(result), 4),
                "whole_run_s": round(total, 3),
            })
            print("  n=%-4d %5d ind %5d aser  %-14s %-11s validacion=%.4fs  "
                  "ejecucion=%.2fs"
                  % (n, inds, asserts, etiqueta, result["status"],
                     rows[-1]["validation_step_s"], total), file=real)

    out = resolve_project_path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    malos = [r for r in rows
             if r["status"] != "explained" or r["support"] != "Action_TakeMedicine"]
    print()
    print("filas: %d, con resultado distinto del esperado: %d" % (len(rows), len(malos)))
    for r in malos:
        print("  %s" % r)
    print("Saved: %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
