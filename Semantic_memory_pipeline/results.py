import json
from pathlib import Path

from rdflib import Graph, OWL, RDF, RDFS, URIRef


PIPELINE_ROOT = Path(__file__).resolve().parent
ONTOLOGY_DIR = PIPELINE_ROOT / "Pruning" / "ontologies"
OUTPUT_PATH = PIPELINE_ROOT / "ontology_statistics.json"

METRICS = ("classes", "object_properties", "datatype_properties")


def analyze_ontology(ontology_path: Path) -> dict[str, int | str]:
    graph = Graph()
    graph.parse(ontology_path)

    class_nodes = (
        set(graph.subjects(RDF.type, OWL.Class))
        | set(graph.subjects(RDF.type, RDFS.Class))
    )
    named_classes = {
        node
        for node in class_nodes
        if isinstance(node, URIRef) and node != OWL.Thing
    }
    object_properties = {
        node
        for node in graph.subjects(RDF.type, OWL.ObjectProperty)
        if isinstance(node, URIRef)
    }
    datatype_properties = {
        node
        for node in graph.subjects(RDF.type, OWL.DatatypeProperty)
        if isinstance(node, URIRef)
    }

    return {
        "file": ontology_path.relative_to(PIPELINE_ROOT).as_posix(),
        "classes": len(named_classes),
        "object_properties": len(object_properties),
        "datatype_properties": len(datatype_properties),
    }


def reduction(source: dict[str, int | str], target: dict[str, int | str]) -> dict[str, float]:
    return {
        metric: round(100.0 * (source[metric] - target[metric]) / source[metric], 2)
        for metric in METRICS
    }


def main() -> None:
    ontology_paths = {
        "T_op": ONTOLOGY_DIR / "T_op.owl",
        "MO": ONTOLOGY_DIR / "MO.owl",
    }
    results = {
        name: analyze_ontology(path)
        for name, path in ontology_paths.items()
    }
    results["reduction_percent"] = reduction(results["MO"], results["T_op"])

    for name in ("MO", "T_op"):
        statistics = results[name]
        print(f"{name} ({statistics['file']}):")
        print(f"  Classes: {statistics['classes']}")
        print(f"  Object properties: {statistics['object_properties']}")
        print(f"  Datatype properties: {statistics['datatype_properties']}")

    print("Reduction (MO -> T_op):")
    for metric in METRICS:
        print(f"  {metric}: {results['reduction_percent'][metric]}%")

    OUTPUT_PATH.write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Results saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
