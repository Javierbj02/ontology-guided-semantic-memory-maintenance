import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from rdflib import Graph, Literal, OWL, RDF, URIRef
from validator.runtime import OntologyRuntime
from scenarios.nominal import cfg_nominal
from project_paths import resolve_project_path


TARGET_STEP = "Move_to_corridor"
OUTPUT_PATH = resolve_project_path("data/ontologies/A_0.owl")

SCENARIO_NS = "https://w3id.org/ogwmm/ontologies/"
SOURCE_IRI = SCENARIO_NS + "T_op.owl"
SNAPSHOT_IRI = SCENARIO_NS + "A_0.owl"

def is_event_class(name):
    name = name.lower()
    return (
        name == "action"
        or name == "event"
        or name.endswith("action")
        or name.endswith("event")
    )

def local_name(iri):
    text = str(iri)
    return text.rsplit("#", 1)[-1].rsplit("/", 1)[-1]

def rewrite_base_iri(path):
    """Rename the snapshot namespace while preserving imported ontology vocabulary."""
    graph = Graph()
    graph.parse(path)
    individuals = set(graph.subjects(RDF.type, OWL.NamedIndividual))
    in_namespace = {
        node
        for triple in graph
        for node in triple
        if isinstance(node, URIRef) and str(node).startswith(SOURCE_IRI + "#")
    }
    unexpected = in_namespace - individuals
    if unexpected:
        raise ValueError(
            "refusing to rewrite the base IRI: the source namespace also holds "
            f"non-individual entities {sorted(local_name(n) for n in unexpected)}"
        )

    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(SOURCE_IRI, SNAPSHOT_IRI), encoding="utf-8")

def snapshot_counts(path):
    """Count serialized assertions; owlready2 also materializes inverse properties."""
    graph = Graph()
    graph.parse(path)

    individuals = set(graph.subjects(RDF.type, OWL.NamedIndividual))
    scenario_inds = {i for i in individuals if str(i).startswith(SCENARIO_NS)}
    inherited_inds = individuals - scenario_inds

    assertions = [
        (s, p, o)
        for s, p, o in graph
        if s in scenario_inds and not (p == RDF.type and o == OWL.NamedIndividual)
    ]

    event_inds = {
        s for s, p, o in assertions
        if p == RDF.type and is_event_class(local_name(o))
    }

    counts = {
        "named_individuals": len(scenario_inds),
        "abox_assertions": len(assertions),
        "type_assertions": 0,
        "object_assertions": 0,
        "data_assertions": 0,
        "event_instances": len(event_inds),
        "event_assertions": 0,
        "inherited_individuals": len(inherited_inds),
    }

    asserted_types = set()
    for s, p, o in assertions:
        if p == RDF.type:
            counts["type_assertions"] += 1
            asserted_types.add(local_name(o).lower())
        elif isinstance(o, Literal):
            counts["data_assertions"] += 1
        else:
            counts["object_assertions"] += 1
        if s in event_inds:
            counts["event_assertions"] += 1

    counts["state_assertions"] = counts["abox_assertions"] - counts["event_assertions"]
    counts["has_goal"] = "goal" in asserted_types
    counts["has_plan"] = "plan" in asserted_types
    counts["has_collaboration"] = any("collaboration" in t for t in asserted_types)
    return counts

def main():
    cfg = cfg_nominal

    rt = OntologyRuntime(
        cfg.ontology_path,
        extra_paths=getattr(cfg, "extra_ontology_paths", []),
    )

    reached = False
    for step in cfg.steps:
        if step.types:
            rt.apply_types(step.types)

        rt.apply_triples(step.asserts, step.retracts, step.updates)

        if step.deletes:
            rt.delete_instances(step.deletes)

        print(f"[APPLIED] {step.name}")

        if step.name == TARGET_STEP:
            reached = True
            break

    if not reached:
        raise ValueError(f"Step '{TARGET_STEP}' not found in scenario.")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    rt.onto.save(file=str(OUTPUT_PATH), format="rdfxml")
    rewrite_base_iri(OUTPUT_PATH)
    print(f"[OK] Snapshot saved to {OUTPUT_PATH}")

    counts = snapshot_counts(OUTPUT_PATH)

    print("\n=== SNAPSHOT COUNTS (scenario ABox) ===")
    print(f"Named individuals: {counts['named_individuals']}")
    print(f"ABox assertions: {counts['abox_assertions']}")
    print(f"  - type assertions: {counts['type_assertions']}")
    print(f"  - object property assertions: {counts['object_assertions']}")
    print(f"  - data property assertions: {counts['data_assertions']}")
    print(f"Event instances: {counts['event_instances']}")
    print(f"Event-evidence assertions: {counts['event_assertions']}")
    print(f"State assertions: {counts['state_assertions']}")
    print(f"Has goal instance: {counts['has_goal']}")
    print(f"Has plan instance: {counts['has_plan']}")
    print(f"Has collaboration instance: {counts['has_collaboration']}")

    print("\n=== INHERITED FROM THE OPERATIONAL TBOX (not part of the counts above) ===")
    print(f"Named individuals: {counts['inherited_individuals']}")

if __name__ == "__main__":
    main()
