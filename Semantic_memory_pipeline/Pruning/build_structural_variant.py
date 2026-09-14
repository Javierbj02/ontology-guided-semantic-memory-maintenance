"""Select properties whose domain and range are named classes in the unenriched module, avoiding dependence on lexical enrichment."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from owlready2 import ThingClass, World

PRUNING_DIR = Path(__file__).resolve().parent
JAR = PRUNING_DIR / "target" / "causal-bot-1.0-SNAPSHOT-jar-with-dependencies.jar"
MERGED = PRUNING_DIR / "ontologies" / "MO.owl"
UNENRICHED = PRUNING_DIR / "ontologies" / "enrichment_variants" / "T_op_none.owl"
PROPS = PRUNING_DIR / "config" / "ablation" / "structural_domain_range.txt"
OUT = PRUNING_DIR / "ontologies" / "enrichment_variants" / "T_op_structural_domain_range.owl"

THING = "http://www.w3.org/2002/07/owl#Thing"


def named_classes(entities) -> set[str] | None:
    """Return class IRIs, or None if any domain or range is not a named class."""
    out = set()
    for e in entities:
        if not isinstance(e, ThingClass):
            return None
        out.add(e.iri)
    return out


def main() -> int:
    if not JAR.exists():
        print(f"Build the module first: mvn -q -o package -DskipTests\n  missing {JAR}")
        return 1
    if not UNENRICHED.exists():
        print(f"Run build_enrichment_variants.py first\n  missing {UNENRICHED}")
        return 1

    world = World()
    unenriched = world.get_ontology("file://" + UNENRICHED.as_posix()).load()
    class_set = {c.iri for c in unenriched.classes() if c.iri != THING}

    merged_world = World()
    merged = merged_world.get_ontology("file://" + MERGED.as_posix()).load()

    selected = []
    for prop in merged.object_properties():
        domain = named_classes(prop.domain)
        range_ = named_classes(prop.range)
        if domain and range_ and domain <= class_set and range_ <= class_set:
            selected.append(prop.iri)
    selected.sort()

    PROPS.write_text("\n".join(selected) + "\n", encoding="utf-8")
    print(f"{len(selected)} candidate properties over {len(class_set)} classes -> {PROPS.name}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["java", "-cp", str(JAR), "mymod.CausalBotCLI",
         "-i", "ontologies/MO.owl",
         "-c", "config/key_terms.txt",
         "-p", str(PROPS.relative_to(PRUNING_DIR)),
         "-o", str(OUT.relative_to(PRUNING_DIR))],
        cwd=PRUNING_DIR, capture_output=True, text=True,
    )
    if result.returncode != 0:
        print(result.stderr.strip()[-500:])
        return 1
    print(f"module written to {OUT}")
    print("Then, from Explanations/:")
    print("  python scripts/run_module_variant_validation.py "
          "../Semantic_memory_pipeline/Pruning/ontologies/enrichment_variants")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
