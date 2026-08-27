# Reproducibility

## Current executable evidence

The public repository contains only the small BioCal-Agent vertical slice and
its licensed mesh inputs. It intentionally excludes private run records, local
solver builds, machine-specific paths, Bath F10 derivatives, AutoFEA inputs,
internal worklogs, and unpublished benchmark outputs.

## Dry-run contract

Use a new run directory:

```bash
python3 -m biocal_agent.run_param_smoke \
  --mesh low \
  --run-dir /tmp/biocal-low-dry-run \
  --dry-run
```

The directory contains:

- `model.feb` — staged model;
- `parameter_run.feb` — generated parameter XML;
- `result.json` — structured trace with status `DRY_RUN`.

The JSON file records absolute local paths by design. Do not commit generated
run records without sanitizing those paths.

## Live solver contract

FEBio is an external dependency and is not bundled. A live run requires an
explicit solver path and produces solver logs plus a parsed scalar result. The
development workspace targeted FEBio 4.12; compatibility with other versions
has not been claimed or systematically tested.

## Test contract

```bash
python3 -m unittest discover -s tests -v
```

The six tests check XML injection, scalar parsing, numeric guards, and model
resolution. They do not validate a live FEBio installation or the proposed
inverse-calibration Agent.

## Benchmark evidence still required

Before claiming an Agent advantage, the project must publish or freeze:

- a disjoint development, validation, and hidden test split;
- parameter bounds and task-generator seed;
- planner prompt and action schema;
- optimizer and stopping-rule configuration;
- solver version and per-run traces;
- equivalent-call weights measured before opening the hidden test split;
- paired error–cost results against a strong deterministic baseline;
- all failed and incomplete tasks.
