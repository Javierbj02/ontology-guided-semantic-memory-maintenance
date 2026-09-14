# Recorded experiment data

`reference_outputs.zip` contains the recorded inputs and outputs needed to repeat the paper's offline analyses. Run this command from the repository root after installing the environment:

```bash
python -m zipfile -e Explanations/data/reproduction/reference_outputs.zip Explanations
```

Extraction restores the six suite directories under `Explanations/outputs/`, including any files with the same names already there. Use separate directories for new model generations.

| Suite | Family | Backend | Runs |
| --- | --- | --- | ---: |
| `generation_suite` | Object loss | Cohere | 180 |
| `generation_suite_ollama` | Object loss | Ollama | 180 |
| `generation_suite_task_failure` | Task failure | Cohere | 180 |
| `generation_suite_task_failure_ollama` | Task failure | Ollama | 180 |
| `baseline_suite` | Object loss | Cohere | 60 |
| `baseline_suite_ollama` | Object loss | Ollama | 60 |

Each framework suite contains six cases, three conditions and ten repetitions. Each baseline suite contains six cases and ten repetitions. The archive includes the saved prompts, raw responses, compiled results or baseline scores, per-run summaries, call metrics where available, and suite manifests and summaries. Local error logs, old summaries, manual runs and generated provenance snapshots are excluded. Absolute `run_dir` values in the framework suite summaries have been converted to paths relative to `Explanations/`; model responses and numerical results are unchanged.

`manifest.json` records the archive's SHA-256 checksum, file and run counts, original suite configurations, and the source and checksum of `provenance_proposal.json`. This standalone fixture is an exact copy of the CG1/PC1/run_10 result used by the provenance benchmark, which selects candidate rank 1. The benchmark and Python tests can use it without extracting the archive.

New model calls are optional and need provider credentials or a configured Ollama service. They are separate experimental runs and are not expected to reproduce the stored responses exactly.
