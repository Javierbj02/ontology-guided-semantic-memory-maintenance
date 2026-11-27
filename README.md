# Ontology-guided evidence-compatibility validation for runtime semantic memory maintenance under dynamic evidence

Companion repository for the paper "Ontology-guided evidence-compatibility validation for runtime semantic memory maintenance under dynamic evidence".

## Repository Structure

- `Semantic_memory_pipeline/`: ontology construction, pruning, and validation utilities.
  - `Inizialization/`: seed-term extraction and term--class matching against the source ontologies.
  - `Pruning/`: Java CLIs for the causality-oriented signature and the locality-based module extraction, plus the runtime benchmark.
  - `Validation/`: ABox instantiation and the competency questions.
- `Explanations/`: causal-validation and Cohere-based candidate-generation experiments.

## Setup

Run setup from the repository root in Bash (on Windows, use Git Bash), and create the Conda environment:

```bash
REPO_ROOT="$(pwd)"
conda env create -f environment.yml
conda activate ogwmm
```

The stored experiments can be reproduced without API credentials. For new Cohere generations, create a local `.env` file and set the API key:

```bash
cd "$REPO_ROOT"
cp .env.example .env
```

```text
COHERE_API_KEY=your_key_here
```

## Reproduction

Each command block starts from a path anchored at `REPO_ROOT`, set during setup. Python analysis scripts resolve `outputs/` and `results/` relative to `Explanations/`.

Restore the recorded experiment data before running the offline analyses:

```bash
cd "$REPO_ROOT"
python -m zipfile -e Explanations/data/reproduction/reference_outputs.zip Explanations
```

The archive contains 720 framework runs and 120 baseline runs, including prompts, raw responses, scores and summaries. Its contents and SHA-256 checksum are described in [the reproduction data](Explanations/data/reproduction/README.md). Extraction restores the six reference suite directories in `Explanations/outputs/`; use separate output directories for new model runs.

Run the Python test suite:

```bash
cd "$REPO_ROOT"
python -m pytest Explanations
```

### 1. Operational semantic memory

Build the pruning module:

```bash
cd "$REPO_ROOT/Semantic_memory_pipeline/Pruning"
mvn -q package
```

Derive the candidate causal properties from the merged ontology. The lexical proxy is applied to IRI local names and labels; comment matching is disabled:

```bash
cd "$REPO_ROOT/Semantic_memory_pipeline/Pruning"
java -cp target/causal-bot-1.0-SNAPSHOT-jar-with-dependencies.jar \
  mymod.FindCausalPropertiesCLI \
  -i ontologies/MO.owl \
  -o config/causal_properties.txt \
  -k caus --no-comments
```

This writes the six properties in `config/causal_properties.txt`. Extract the operational TBox from the merged ontology, the seed classes, and those properties:

```bash
cd "$REPO_ROOT/Semantic_memory_pipeline/Pruning"
java -cp target/causal-bot-1.0-SNAPSHOT-jar-with-dependencies.jar \
  mymod.CausalBotCLI \
  -i ontologies/MO.owl \
  -c config/key_terms.txt \
  -p config/causal_properties.txt \
  -o ontologies/T_op.owl
```

`Semantic_memory_pipeline/Pruning/ontologies/` holds the canonical `MO.owl` and `T_op.owl`. `Explanations/data/ontologies/` holds the copy loaded at runtime by the experiments.

`MO.owl` is an input, not an output. Nothing in this repository writes it: SOMA and OCRA were merged once with an ontology editor, outside this pipeline, and every command below takes the result as given. SOMA imports DUL 3.34 (`http://www.ease-crc.org/ont/DUL.owl`), and that is the version of DUL the merge contains; `ontologies/DUL-3.34.owl` is a copy of it. The logical axioms of `MO.owl` are exactly those of SOMA, DUL 3.34 and OCRA: the merge changed only annotations (it adds `rdfs:isDefinedBy` triples and drops some `rdfs:label` triples). `tools/MergeCheck.java` checks this and also extracts the BOT module of the union of the three sources with the same signature, which is `T_op.owl` axiom for axiom:

```bash
cd "$REPO_ROOT/Semantic_memory_pipeline/Pruning"
javac -cp target/causal-bot-1.0-SNAPSHOT-jar-with-dependencies.jar tools/MergeCheck.java
java -cp "target/causal-bot-1.0-SNAPSHOT-jar-with-dependencies.jar;tools" \
  MergeCheck . ontologies/DUL-3.34.owl "DUL 3.34" ontologies/DUL-3.34.owl
```

The classpath separator above is the Windows one; on Linux or macOS, use `:` instead of `;`. Expected result: 2370 logical axioms in `MO.owl` and 2370 in the union, with no axiom in one and not in the other; the same 30-symbol signature; and a BOT module of the union with the 317 logical axioms of `T_op.owl`, again with no difference. `ontologies/DUL.owl` is DUL 4.2, not the version SOMA imports. Passing it as the second argument gives 2373 logical axioms in the union and a module of 320, with 5 and 8 differences that all come from the DUL version and not from the merge.

Everything downstream of `MO.owl` is reproducible with the commands given here.

### 2. Structural and runtime comparison

Entity counts and reduction percentages, written to `Semantic_memory_pipeline/ontology_statistics.json`:

```bash
cd "$REPO_ROOT"
python Semantic_memory_pipeline/results.py
```

Classes are counted as named classes, excluding `owl:Thing`; the same criterion is applied to both ontologies.

Load and reasoning times under HermiT. The script benchmarks one ontology per invocation, because owlready2 keeps a single global world and reasoning over a second ontology in the same process would measure the union of both:

```bash
cd "$REPO_ROOT/Semantic_memory_pipeline/Pruning"
python results_ablation.py MO.owl MO_benchmark.txt
python results_ablation.py T_op.owl T_op_benchmark.txt
```

Reasoning over the merged ontology takes several minutes. Both ontologies must be measured on the same machine and with the same Java and owlready2 versions for the comparison to be meaningful.

Axiom counts and description-logic expressivity. These are structural properties: unlike load or reasoning time they do not depend on the machine, the JVM or the reasoner version, so they are reproducible exactly.

```bash
cd "$REPO_ROOT/Semantic_memory_pipeline/Pruning"
java -cp target/causal-bot-1.0-SNAPSHOT-jar-with-dependencies.jar \
  mymod.OntologyProfileCLI -i ontologies/MO.owl -i ontologies/T_op.owl -o profile.txt
```

Comparison of modularisation methods. Builds the three standard locality-based extractors over the same signature, plus two size-matched controls that are not modules, and reports their profile, their reasoning time and whether they still support the validation task:

```bash
cd "$REPO_ROOT/Semantic_memory_pipeline/Pruning"
java -cp target/causal-bot-1.0-SNAPSHOT-jar-with-dependencies.jar \
  mymod.ModuleVariantsCLI -i ontologies/MO.owl \
  -c config/key_terms.txt -p config/causal_properties.txt -d ontologies/variants

for v in BOT STAR TOP RANDOM RANDOMAX; do
  python results_ablation.py variants/T_op_$v.owl ontologies/variants/bench_$v.txt
done

cd ../../Explanations
python scripts/run_module_variant_validation.py \
  ../Semantic_memory_pipeline/Pruning/ontologies/variants
```

The last script installs each variant as the operational TBox in turn, runs V1--V6, and restores the original file, checking its digest afterwards.

Ablation of the causal enrichment. Each candidate property set in `config/ablation/` produces one operational TBox, so the ablation reported in the paper is regenerated from the repository rather than assembled by hand. The structural variant is the alternative selection rule: every object property whose domain and range are both named classes of the module built with no enrichment.

```bash
cd "$REPO_ROOT/Semantic_memory_pipeline/Pruning"
python build_enrichment_variants.py
python build_structural_variant.py

cd ../../Explanations
python scripts/run_module_variant_validation.py \
  ../Semantic_memory_pipeline/Pruning/ontologies/enrichment_variants
```

### 3. Competency-question coverage

```bash
cd "$REPO_ROOT"
python Semantic_memory_pipeline/Validation/instantiation.py \
  ../Pruning/ontologies/T_op.owl data/T_op_instantiated.owl
python Semantic_memory_pipeline/Validation/CQs.py
```

### 4. Initial runtime memory

Export the pre-discrepancy snapshot and report its assertion counts:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/export_A0.py
```

The counts are taken from the serialised snapshot and cover the scenario individuals; individuals inherited from the operational TBox are reported separately.

### 5. Causal-validation benchmark

```bash
cd "$REPO_ROOT"
python Explanations/src/scenarios/run_causal_validation_benchmark.py
```

Boundary probes. Five cases that are deliberately not derived from the constraints of the validation policy, each recording the validator's decision next to the decision a reader of the scenario would give:

```bash
cd "$REPO_ROOT/Explanations"
python -m src.scenarios.boundary.run_boundary_probes
```

Results are written to `Explanations/results/boundary_probes.csv`.

Sensitivity of the validation result to the policy, run on both families so that the question is whether a component moves the result the same way in each. Two axes: the candidate window swept over 1, 2, 3, 5 and no bound, and each conjunct of the validation criterion switched off in turn:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/sensitivity_sweep.py \
  --out results/sensitivity_sweep.json
```

Section 6.3.1 attributes the effect of the causality-oriented enrichment to the support link being uncommittable without it. This turns that attribution into a measurement: it installs the unenriched TBox and switches C_link off, and reports whether the benchmark returns to its full score:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/cross_check_link_conjunct.py --variant none \
  --out results/cross_check_link.json
```

Second discrepancy family: task-execution failure. The discrepancy is the assertion of a failed execution state on an action rather than the retraction of a location, and the six cases mirror V1--V6 case for case so that the two families are compared on the same instrument. Same hospital, same source ontologies, same operational TBox:

```bash
cd "$REPO_ROOT"
python Explanations/src/scenarios/run_task_failure_benchmark.py
```

Results are written to `Explanations/results/task_failure_benchmark.csv`.

The score alone says little about a benchmark its authors designed, so the diagnosis script reports which conjunct rejected which candidate in each case, ablates the two things the family had to generalise, and repeats the six cases with the reasoner enabled:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/diagnose_task_failure.py \
  --out results/task_failure_diagnosis.json
```

Either benchmark can be run against every module variant, and `--family both` runs both and prints them side by side, which is what shows whether a component of the extraction matters equally for the two families:

```bash
cd "$REPO_ROOT/Explanations"
python scripts/run_module_variant_validation.py \
  ../Semantic_memory_pipeline/Pruning/ontologies/enrichment_variants --family both
python scripts/run_module_variant_validation.py \
  ../Semantic_memory_pipeline/Pruning/ontologies/variants --family both
```

### 6. Provenance and the lifecycle of a committed proposal

Everything above is a single round: a discrepancy is observed, support is looked for, a proposal is probed, and the run ends without writing anything. This section is what happens when the loop is closed and the memory is kept.

The provenance vocabulary is a separate artefact, deliberately: it is metadata about assertions and does not belong in the operational TBox, which is left untouched so that its reported size and reasoning cost still describe it.

```bash
cd "$REPO_ROOT"
python Explanations/scripts/build_maintenance_ontology.py
```

The two-round benchmark commits the rank-1 proposal produced by command-a for CG1/PC1/run_10, then observes the same kind of discrepancy again over the committed memory. The exact original result is included as `Explanations/data/reproduction/provenance_proposal.json`, so this benchmark and its tests work without restoring the archive or generating new proposals:

```bash
cd "$REPO_ROOT"
python Explanations/src/scenarios/run_provenance_benchmark.py
```

Seven conditions, written to `Explanations/results/provenance_benchmark.csv`. P0 is the control, the same memory committed without the proposal. P1 records provenance without acting on it, which is the framework as evaluated everywhere else given only the ability to persist. P2 enforces it. P3 and P4 are the lifecycle transitions, an independent observation and a retraction. P5 and P6 exist to stop a wrong reading of P2: they show that whether the candidate window happens to put a committed proposal out of reach depends on how soon the next discrepancy arrives and on how the window is set, so recency is not the guard.

The rate over every proposal the suites produced, for both families:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/measure_self_validation.py \
  --out results/self_validation_rate.json
```

No API call: the raw responses are read from disk. It takes about ninety seconds.

Provenance is off unless a scenario asks for it (`track_provenance=True` on the `ExperimentConfig`), so every benchmark in the sections above runs exactly as it did before the layer existed. That is checked rather than assumed: V1--V6, W1--W6, the boundary probes, the sensitivity sweep and the module variants are unchanged, and all 720 stored generation runs re-score with no differences.

How validation behaves as the memory grows. Repeats V1 with the memory padded by distractor events that survive the participant conjunct and are rejected on location, so the criterion is exercised rather than short-circuited:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/measure_abox_scaling.py --hard --reps 3 \
  --sizes 0 100 500 2000 --out results/abox_scaling.json
```

No API calls. Reports the decision, the selected support, the time of the validation step and the time of the whole run, for the deployed candidate window and for no window bound.

### 7. Candidate-generation suite

Recompute aggregates and the run-1 report from the restored reference suite. The qualitative report lists invalid responses separately and counts hypotheses only from schema-valid runs:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/aggregate_generation_suite.py
python Explanations/scripts/summarize_generation_run1.py
```

To collect new model outputs, run ten repetitions per case and condition in separate directories. These calls require the selected provider and may produce different responses from the recorded runs. The default family is object loss; `--family task_failure` selects WG1--WG6:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/run_generation_suite.py --runs 10 \
  --output-dir outputs/new_generation_suite
python Explanations/scripts/run_generation_suite.py --runs 10 \
  --family task_failure --output-dir outputs/new_generation_suite_task_failure
```

For Ollama, add `--provider ollama --model gemma4:31b-cloud` and choose a separate output directory. The local Ollama daemon must be available; cloud models require authentication through `ollama signin`.

Before spending any API calls, check that the admissibility gate discriminates for the family you are about to run. The script pushes hand-written proposals through the real path and reports what each case accepts and rejects, which catches a gate that is vacuous in either direction:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/dry_run_gate.py --family task_failure \
  --out results/dry_run_gate_task_failure.json
```

Ontology-free baseline for the proposal stage. Same model and same JSON envelope, but without the operational vocabulary, without the list of identifiers present in memory, and without the requirement that a proposal be expressed over that vocabulary:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/run_baseline_suite.py --provider cohere --runs 10 \
  --output-dir outputs/new_baseline_suite
python Explanations/scripts/run_baseline_suite.py --provider ollama \
  --model gemma4:31b-cloud --runs 10 --sleep-s 1.0 \
  --output-dir outputs/new_baseline_suite_ollama
```

Each candidate is scored as structural, expressible in the operational TBox, and adequate, the last using the same admissibility gate as framework proposals. The analyses below use the restored reference suites by default; pass the new suite directory to analyse a fresh generation.

Upper bound for the baseline under the most generous post-processing. Every proposed symbol is rewritten to the entity or class it matches, by normalised string and then by shared content token against the entities present in the case and the vocabulary of the operational TBox; every event class that still does not resolve is mapped to `DUL.Event`. The rewritten proposals go through the same admissibility gate. This produces the `after relinking` rows of the baseline table. No API calls:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/rescore_baseline_relinked.py \
  --suite-dir outputs/baseline_suite --out results/baseline_relinked_cohere.json
python Explanations/scripts/rescore_baseline_relinked.py \
  --suite-dir outputs/baseline_suite_ollama --out results/baseline_relinked_ollama.json
```

Statistics for the proposal benchmark. Recomputes every interval, test and effect size the paper reports about condition and backend effects, from the stored run summaries. The unit of analysis is the case-by-backend pair, because candidates from the same run are not independent:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/generation_statistics.py \
  --json results/generation_statistics.json
```

Re-scoring an already generated suite with the current validator, from the stored raw responses and without calling any model. Useful after a change to the validator, to see whether any published figure moves:

```bash
cd "$REPO_ROOT"
python Explanations/scripts/rescore_generation_suite.py \
  --suite-dir outputs/generation_suite --out results/rescore_generation_suite.jsonl
python Explanations/scripts/rescore_baseline_suite.py \
  --suite-dir outputs/baseline_suite --out results/rescore_baseline_suite.jsonl
```

Reasoning-time campaign. Each artefact is measured in its own process, five repetitions interleaved across artefacts in a single session, which is what the reported means and standard deviations are computed from:

```bash
cd "$REPO_ROOT/Semantic_memory_pipeline/Pruning"
mkdir -p bench
for i in 1 2 3 4 5; do
  python results_ablation.py MO.owl                                                bench/MO_rep$i.txt
  python results_ablation.py T_op.owl                                              bench/T_op_rep$i.txt
  python results_ablation.py variants/T_op_STAR.owl                                bench/STAR_rep$i.txt
  python results_ablation.py variants/T_op_TOP.owl                                 bench/TOP_rep$i.txt
  python results_ablation.py variants/T_op_RANDOM.owl                              bench/RANDOM_rep$i.txt
  python results_ablation.py variants/T_op_RANDOMAX.owl                            bench/RANDOMAX_rep$i.txt
  python results_ablation.py enrichment_variants/T_op_structural_domain_range.owl  bench/STRUCT_rep$i.txt
done
python aggregate_bench.py --json bench/summary.json
```

The main result files are stored in `Explanations/results/`:

- `causal_validation_benchmark.csv`
- `causal_validation_benchmark.md`
- `task_failure_benchmark.csv` and `task_failure_benchmark.md`
- `provenance_benchmark.csv`, `provenance_benchmark.md` and `provenance_benchmark.json`
- `boundary_probes.csv`
- `generation_suite/aggregates/`
- `generation_suite/run1_candidate_summary.md`

Raw generation outputs and per-suite summaries are written to `Explanations/outputs/`, which is ignored by Git. The recorded runs used for the paper are distributed in `Explanations/data/reproduction/reference_outputs.zip`; the framework summary is restored to `Explanations/outputs/generation_suite/suite_summary.jsonl`. Local regression dumps (`_regr*.jsonl`) and the superseded `suite_summary_old.jsonl` are also ignored.
