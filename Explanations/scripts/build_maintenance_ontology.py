"""Build the provenance vocabulary in maintenance.owl separately from the operational TBox."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from rdflib import Graph, Literal, Namespace, RDF, RDFS, OWL, URIRef, XSD

from project_paths import resolve_project_path
from validator import provenance as prov

ONT_IRI = prov.MAINTENANCE_ONTOLOGY_IRI
NS = Namespace(ONT_IRI + "#")
OUTPUT_PATH = resolve_project_path(prov.MAINTENANCE_ONTOLOGY_PATH)

PROPERTIES = [
    (prov.PROVENANCE_PROP,
     "Where a stored assertion came from.",
     "One of %s." % ", ".join(prov.PROVENANCE_VALUES)),
    (prov.STATUS_PROP,
     "What the system currently commits to for this assertion.",
     "One of %s." % ", ".join(prov.STATUS_VALUES)),
    (prov.SOURCE_PROP,
     "Identifier of the run or observation the assertion came from.",
     "Free text; recorded for auditing, never read by the validator."),
    (prov.SEQUENCE_PROP,
     "Position of the event in the memory's history.",
     "Integer; lets the candidate window apply across sessions."),
]


def build() -> Graph:
    g = Graph()
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("xsd", XSD)
    g.bind("maint", NS)

    ont = URIRef(ONT_IRI)
    g.add((ont, RDF.type, OWL.Ontology))
    g.add((ont, RDFS.comment, Literal(
        "Provenance and epistemic status for assertions held in an operational "
        "semantic memory. Loaded alongside the operational TBox; the TBox "
        "itself is not modified.")))

    for local, label, comment in PROPERTIES:
        p = NS[local]
        g.add((p, RDF.type, OWL.DatatypeProperty))
        g.add((p, RDFS.range,
               XSD.integer if local == prov.SEQUENCE_PROP else XSD.string))
        g.add((p, RDFS.label, Literal(local)))
        g.add((p, RDFS.comment, Literal(label + " " + comment)))
    return g


def main() -> int:
    g = build()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUTPUT_PATH), format="xml")
    print("[maintenance] wrote %s" % OUTPUT_PATH)
    print("[maintenance] %d triples, %d data properties"
          % (len(g), len(PROPERTIES)))

    from validator.runtime import OntologyRuntime
    rt = OntologyRuntime(prov.MAINTENANCE_ONTOLOGY_PATH)
    missing = [local for local, _, _ in PROPERTIES
               if getattr(rt.ns, local, None) is None]
    if missing:
        print("[maintenance] FALLO: owlready2 no expone %s" % missing)
        return 1
    print("[maintenance] owlready2 expone las %d propiedades" % len(PROPERTIES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
