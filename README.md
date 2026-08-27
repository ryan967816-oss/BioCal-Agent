# BioCal-Agent

**A tool-using research prototype for budgeted inverse finite-element calibration of soft tissue.**

> Current status: the Python–FEBio parameter-tool vertical slice is implemented
> and unit-tested. The full LLM planner, optimizer loop, hidden evaluator, and
> matched-budget benchmark remain proposed work.

BioCal-Agent studies a narrow question: can a sequential policy reduce expensive
high-fidelity FEBio calls while preserving held-out biomechanical prediction?
The target Agent chooses the constitutive family, mesh fidelity, solver-recovery
action, and stopping time. Continuous material parameters are estimated by a
deterministic optimizer rather than generated directly by an LLM.

![BioCal-Agent architecture](docs/figures/biocal_agent_architecture.png)

## What is implemented

The executable vertical slice in `biocal_agent/run_param_smoke.py`:

- validates Young's modulus, Poisson's ratio, timeout, and thread count;
- selects one of three vendored FEBio mesh fidelities;
- generates a FEBio `param_run` XML document;
- creates a fresh run directory and stages the selected model;
- invokes FEBio as a bounded subprocess for a live run;
- extracts one finite rigid-body reaction-force scalar;
- writes a JSON trace containing parameters, hashes, command, runtime settings,
  status, and solver outcome.

Six standard-library `unittest` cases cover the current input and output
contract. Three dry-run packages were generated in the private development
workspace, but run records are deliberately not published because they contain
machine-specific absolute paths.

## What remains proposed

- a single LLM planner with a frozen typed action space;
- BO/TPE/CMA-ES or another deterministic continuous-parameter optimizer;
- Neo-Hookean versus Gent model-family selection;
- complete force–indentation curve extraction;
- coarse/medium/fine budget accounting and adaptive stopping;
- a hidden evaluator using the final 30% of each curve;
- a 32-task matched-budget benchmark against strong non-Agent baselines;
- any clinical, robotic, or patient-specific validation.

See [Architecture](docs/ARCHITECTURE.md) for the implemented/proposed boundary.

## Technology stack

| Layer | Technology | Status |
|---|---|---|
| Control adapter | Python 3 standard library | Implemented |
| Solver interface | `subprocess.run()` calling an external FEBio executable | Implemented |
| Model and parameter input | FEBio `.feb` XML via `xml.etree.ElementTree` | Implemented |
| Output contract | FEBio text scalar plus structured JSON trace | Implemented |
| Numerical engine | FEBio; not bundled in this repository | External dependency |
| Sequential planner | LLM constrained to model/fidelity/recovery/stop actions | Proposed |
| Continuous search | Deterministic optimizer | Proposed |
| Hidden evaluation | held-out curve NRMSE and equivalent-call accounting | Proposed |

Node.js, LaTeX, and PowerPoint tooling used to build the accompanying talk are
presentation infrastructure, not part of the Agent runtime.

## Quick start

Python 3.10 or newer is recommended. A dry run does not require FEBio:

```bash
python3 -m biocal_agent.run_param_smoke \
  --mesh low \
  --run-dir /tmp/biocal-low-dry-run \
  --dry-run
```

For a live run, install FEBio separately and pass its executable explicitly:

```bash
python3 -m biocal_agent.run_param_smoke \
  --solver /absolute/path/to/febio4 \
  --mesh low \
  --run-dir /tmp/biocal-low-live \
  --young-modulus 1.0 \
  --poisson-ratio 0.3 \
  --timeout-seconds 60 \
  --omp-threads 1
```

Every run directory must be new; the tool refuses to overwrite an existing
directory.

Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

## Scientific framing

The benchmark hypothesis is intentionally falsifiable: at non-inferior
held-out NRMSE, the Agent should reduce high-fidelity-equivalent FEBio calls
relative to a matched deterministic multi-fidelity strategy. No efficiency
advantage is claimed until the frozen hidden-task experiment is completed.

The design is motivated by FEBio's biomechanics-specific finite-element
framework, known soft-tissue parameter-identifiability limits, learned
indentation inversion, and efficient optimization for computational mechanics.
The key sources are listed in [References](docs/REFERENCES.md).

## Scope and safety boundary

This repository is a research prototype. It is not a medical device, diagnostic
system, surgical controller, or validated patient-specific model. The current
code has not been evaluated on patient data or in a clinical/robotic closed
loop. Future robotic use would require independent hardware safety limits,
physical validation, clinician supervision, and a separately validated hidden
evaluation protocol.

## Third-party material and license

Project-authored code is released under the [MIT License](LICENSE). The three
vendored mesh examples retain the upstream FEBioUncertainSCI MIT license and
provenance record; see [Third-party notices](THIRD_PARTY_NOTICES.md).
