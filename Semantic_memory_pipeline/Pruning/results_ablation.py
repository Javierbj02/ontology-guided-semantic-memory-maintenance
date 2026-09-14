import sys
import time
from pathlib import Path
from owlready2 import *
import types

PRUNING_DIR = Path(__file__).resolve().parent

# Benchmark one ontology per process: sync_reasoner() uses the entire global world.
USAGE = "Usage: python results_ablation.py <ontology.owl> <output_file.txt>"

def benchmark_ontology(ontology_path, output_file):
    start_total = time.time()
    
    ontology_file = PRUNING_DIR / "ontologies" / ontology_path
    onto = get_ontology("file://" + ontology_file.resolve().as_posix()).load()
    load_time = time.time() - start_total

    classes = list(onto.classes())
    axioms = len(list(onto.get_triples()))

    ontology_ns = types.SimpleNamespace()
    with onto:
        for cls in classes:
            setattr(ontology_ns, cls.name, cls)

    instances_to_create = []
    created_count = 0
    for cls in classes[:8]:
        if not cls.name.startswith("owl:") and not cls.name.startswith("rdf:") and not cls.name.startswith("rdfs:"):
            instances_to_create.append((cls.name, f"Instance_{created_count}"))
            created_count += 1
            if created_count >= 8:
                break

    start_inst = time.time()
    created_instances = []
    with onto:
        for cls_name, inst_name in instances_to_create:
            cls = getattr(ontology_ns, cls_name, None)
            if cls:
                inst = cls(inst_name)
                created_instances.append(inst)
    inst_time = time.time() - start_inst


    num_instances = len(instances_to_create)
    instances_per_sec = 0
    if inst_time > 0:
        instances_per_sec = num_instances / inst_time

    start_reason = time.time()
    with onto:
        sync_reasoner()
    reason_time = time.time() - start_reason

    total_time = time.time() - start_total

    output_path = PRUNING_DIR / output_file
    with output_path.open("w", encoding="utf-8") as f:
        f.write(f"Ontology: {ontology_path}\n")
        f.write(f"Reasoner: HermiT\n")
        f.write(f"Total execution time: {total_time:.4f} seconds\n\n")
        
        f.write("ONTOLOGY STATISTICS:\n")
        f.write(f"Estimated axioms: {axioms}\n")
        f.write("Entity counts are reported by Semantic_memory_pipeline/results.py,\n")
        f.write("which applies one counting criterion across the whole pipeline.\n\n")
        
        
        f.write("INSTANCE CREATION BENCHMARK:\n")
        f.write(f"Instances created: {len(instances_to_create)}\n")
        f.write(f"Time: {inst_time:.9f} seconds\n")
        if inst_time > 0:
            f.write(f"Speed: {len(instances_to_create)/inst_time:.2f} instances/second\n")
        f.write("\n")
        
        f.write("REASONER BENCHMARK (HermiT):\n")
        f.write(f"Time: {reason_time:.4f} seconds\n")
        f.write("\n")
        
        f.write("LOAD TIME:\n")
        f.write(f"{load_time:.4f} seconds\n")
        
if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(USAGE)
        sys.exit(1)
    benchmark_ontology(sys.argv[1], sys.argv[2])
