"""Build an operational TBox for each property set in config/ablation/."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PRUNING_DIR = Path(__file__).resolve().parent
JAR = PRUNING_DIR / "target" / "causal-bot-1.0-SNAPSHOT-jar-with-dependencies.jar"
CONFIG_DIR = PRUNING_DIR / "config" / "ablation"
OUT_DIR = PRUNING_DIR / "ontologies" / "enrichment_variants"

VARIANTS = [
    ("none", "no causal properties"),
    ("vocabulary_only", "causesTransition and isCausedByEvent"),
    ("event_to_event_only", "causes, directlyCauses, isReactionTo, isDirectReactionTo"),
    ("iri_or_label", "IRI local name or label contains caus (the configuration used)"),
    ("iri_label_or_comment", "IRI, label or comment contains caus"),
]


def main() -> int:
    if not JAR.exists():
        print(f"Build the module first: mvn -q -o package -DskipTests\n  missing {JAR}")
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, description in VARIANTS:
        props = CONFIG_DIR / f"{name}.txt"
        if not props.exists():
            print(f"  {name}: missing {props}, skipped")
            continue
        out = OUT_DIR / f"T_op_{name}.owl"
        result = subprocess.run(
            ["java", "-cp", str(JAR), "mymod.CausalBotCLI",
             "-i", "ontologies/MO.owl",
             "-c", "config/key_terms.txt",
             "-p", str(props.relative_to(PRUNING_DIR)),
             "-o", str(out.relative_to(PRUNING_DIR))],
            cwd=PRUNING_DIR, capture_output=True, text=True,
        )
        status = "ok" if result.returncode == 0 else "FAILED"
        n_props = sum(1 for line in props.read_text(encoding="utf-8").splitlines() if line.strip())
        print(f"  {name:<22} {n_props:>2} properties  {status}  ({description})")
        if result.returncode != 0:
            print(result.stderr.strip()[-300:])

    print(f"\nvariants written to {OUT_DIR}")
    print("Then, from Explanations/:")
    print("  python scripts/run_module_variant_validation.py "
          "../Semantic_memory_pipeline/Pruning/ontologies/enrichment_variants")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
