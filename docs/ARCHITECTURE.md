# Architecture

BioCal-Agent separates sequential decisions from numerical computation and
from hidden scoring.

```mermaid
flowchart LR
    A[Observed curve and geometry] --> B[Single planner]
    B -->|family, fidelity, recovery, stop| C[Deterministic optimizer]
    C -->|continuous parameters| D[Python–FEBio adapter]
    D -->|XML + fresh run directory| E[FEBio]
    E -->|force response + solver status| D
    D --> F[Immutable JSON trace]
    F --> B
    F --> G[Hidden evaluator]
    H[Held-out final 30%] --> G
    G -. no feedback .-> B
```

## Implemented vertical slice

The current Python adapter implements the following contract:

1. validate material and runtime inputs;
2. resolve a low, medium, or high FEBio mesh;
3. create a new run directory and copy the selected model;
4. generate `parameter_run.feb` with Young's modulus and Poisson's ratio;
5. execute `febio4 -task=param_run` with a timeout;
6. save solver stdout and stderr;
7. parse one finite rigid-body reaction-force value;
8. save a `result.json` trace with SHA-256 hashes and run metadata.

The implementation uses Python type annotations, CLI enumerations, fixed JSON
fields, and explicit numeric validation. It does **not** yet provide a formal
Pydantic or JSON Schema tool runtime.

## Target Agent loop

The proposed planner may choose only four classes of discrete actions:

- constitutive family;
- mesh fidelity;
- solver recovery or retry;
- stop and return the best candidate.

The planner must not directly invent final material parameters. A deterministic
optimizer owns the continuous search, FEBio owns the forward response, and the
hidden evaluator owns the held-out score.

## Status matrix

| Component | Status | Evidence in this repository |
|---|---|---|
| Three mesh fidelities | Implemented | vendored `Model1.feb`–`Model3.feb` |
| Input validation | Implemented | `validate_numeric_inputs` |
| XML parameter injection | Implemented | `build_parameter_run_xml` |
| Fresh run directories | Implemented | overwrite refusal in `run_smoke` |
| FEBio subprocess and timeout | Implemented | `subprocess.run` path |
| Scalar force extraction | Implemented | `parse_scalar_output` |
| SHA-256 and JSON trace | Implemented | `result.json` contract |
| Unit tests | Verified | 6/6 tests pass |
| LLM planner | Proposed | no runtime implementation yet |
| Deterministic optimizer loop | Proposed | no runtime implementation yet |
| Full curve extraction | Proposed | current output is one scalar |
| Hidden evaluator | Proposed | protocol only |
| 32-task benchmark | Proposed | not executed |

## Information boundary

The intended evaluator receives the held-out final 30% of each force–indentation
curve only after the policy, prompt, tool versions, task split, and thresholds
are frozen. Its score cannot be written back to the calibration loop. This
separation is necessary to test extrapolation rather than repeated tuning on
the test signal.
