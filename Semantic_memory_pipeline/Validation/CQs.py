"""Check five competency-question answer patterns; exit successfully only when all pass."""

import sys
from pathlib import Path

from owlready2 import *
from rdflib import Graph

VALIDATION_DIR = Path(__file__).resolve().parent
ontology_file = (VALIDATION_DIR / "data" / "T_op_instantiated.owl").resolve()
onto = get_ontology("file://" + ontology_file.as_posix()).load()
g = default_world.as_rdflib_graph()

g.bind("dul", "http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#")
g.bind("ocra", "http://www.iri.upc.edu/groups/perception/OCRA/ont/ocra.owl#")
g.bind("soma", "http://www.ease-crc.org/ont/SOMA.owl#")

OUTCOMES = []


def local(node):
    return str(node).rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def run_sparql(name, sparql, expected=()):
    """Each expected individual must occur somewhere in the query results."""
    print("\n" + "-" * 60)
    print(name)
    results = list(g.query(sparql))
    if not results:
        print("(no results)")
    else:
        for row in results:
            print(tuple(local(x) for x in row))

    seen = {local(x) for row in results for x in row}
    missing = [e for e in expected if e not in seen]
    ok = bool(results) and not missing
    OUTCOMES.append((name.split(" - ")[0], ok, missing))
    print("expected: %s" % (", ".join(expected) if expected else "(none declared)"))
    print("outcome : %s%s" % ("PASS" if ok else "FAIL",
                              "" if ok else "  missing: " + ", ".join(missing)))


cq1 = """
PREFIX dul: <http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#>
SELECT DISTINCT ?goal WHERE {
  ?goal a dul:Goal .
}
ORDER BY ?goal
"""
run_sparql("CQ1 - What is the operational goal pursued in the current hospital-assistance episode?",
           cq1, expected=("Goal_DeliveryAssistance",))

cq2 = """
PREFIX dul: <http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#>
SELECT DISTINCT ?plan WHERE {
  ?goal a dul:Goal .
  ?plan a dul:Plan ;
        dul:hasComponent ?goal .
}
ORDER BY ?plan
"""
run_sparql("CQ2 - Which plan is used to achieve that goal?",
           cq2, expected=("Plan_DeliverMedicine",))

cq3 = """
PREFIX dul: <http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#>
SELECT DISTINCT ?agent ?location WHERE {
  ?agent a dul:Agent ;
         dul:hasLocation ?location .
}
ORDER BY ?agent ?location
"""
run_sparql("CQ3 - Which agents participate in the episode, and where are they currently located?",
           cq3, expected=("Agent_Nurse", "Agent_Shadow"))

cq4 = """
PREFIX ocra: <http://www.iri.upc.edu/groups/perception/OCRA/ont/ocra.owl#>
PREFIX dul:  <http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#>
SELECT DISTINCT ?collab ?agent WHERE {
  ?collab a ocra:Collaboration ;
          dul:hasParticipant ?agent .
  ?agent a dul:Agent .
}
ORDER BY ?collab ?agent
"""
run_sparql("CQ4 - Which collaboration is currently active, and which agents take part in it?",
           cq4, expected=("Collaboration_Collaborate", "Agent_Nurse", "Agent_Shadow"))

cq5 = """
PREFIX dul: <http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#>
SELECT DISTINCT ?object ?placeOrHolder WHERE {
  ?object a dul:PhysicalObject ;
          dul:hasLocation ?placeOrHolder .
}
ORDER BY ?object ?placeOrHolder
"""
run_sparql("CQ5 - Which task-relevant physical object is currently present, and where is it situated?",
           cq5, expected=("PhysicalObject_Medicine1",))

print("\n" + "=" * 60)
passed = sum(1 for _name, ok, _missing in OUTCOMES if ok)
print("competency-question coverage: %d/%d" % (passed, len(OUTCOMES)))
for name, ok, missing in OUTCOMES:
    print("  %-4s %s%s" % (name, "PASS" if ok else "FAIL",
                           "" if ok else "  missing: " + ", ".join(missing)))
sys.exit(0 if passed == len(OUTCOMES) else 1)
