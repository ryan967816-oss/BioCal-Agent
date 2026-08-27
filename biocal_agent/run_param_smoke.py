#!/usr/bin/env python3
"""Run the first small BioCal-Agent FEBio parameter smoke.

This vertical slice intentionally returns one final reaction-force scalar.  It
proves parameter injection, three-fidelity model selection, FEBio execution,
and machine-readable extraction before the indentation curve environment is
built.  It is not the final benchmark runner.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parent
VENDOR_DIR = ROOT / "vendor" / "febio_uncertainsci"
MESH_MODELS = {
    "low": VENDOR_DIR / "Model1.feb",
    "medium": VENDOR_DIR / "Model2.feb",
    "high": VENDOR_DIR / "Model3.feb",
}
PARAMETERS = {
    "young_modulus": "fem.material[0].E",
    "poisson_ratio": "fem.material[0].v",
}
REACTION_FORCE_OUTPUT = "fem.rigidbody('rigid').Fx"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_numeric_inputs(
    young_modulus: float,
    poisson_ratio: float,
    timeout_seconds: float,
    omp_threads: int,
) -> None:
    if not math.isfinite(young_modulus) or young_modulus <= 0:
        raise ValueError("young_modulus must be finite and positive")
    if not math.isfinite(poisson_ratio) or not (-1.0 < poisson_ratio < 0.5):
        raise ValueError("poisson_ratio must be finite and lie in (-1, 0.5)")
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be finite and positive")
    if omp_threads <= 0:
        raise ValueError("omp_threads must be positive")


def build_parameter_run_xml(
    young_modulus: float,
    poisson_ratio: float,
    output_filename: str = "out.txt",
) -> str:
    """Return the FEBio ``param_run`` document for one material candidate."""

    root = ET.Element("febio_run", {"version": "1.0"})
    parameters = ET.SubElement(root, "Parameters")
    values = {
        PARAMETERS["young_modulus"]: young_modulus,
        PARAMETERS["poisson_ratio"]: poisson_ratio,
    }
    for name, value in values.items():
        node = ET.SubElement(parameters, "param", {"name": name})
        node.text = format(value, ".17g")

    output = ET.SubElement(root, "Output")
    ET.SubElement(output, "file").text = output_filename
    ET.SubElement(output, "param", {"name": REACTION_FORCE_OUTPUT})
    ET.indent(root, space="    ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(
        root, encoding="unicode"
    ) + "\n"


def parse_scalar_output(text: str) -> float:
    tokens = text.split()
    if len(tokens) != 1:
        raise ValueError(f"expected exactly one FEBio scalar, observed {len(tokens)}")
    value = float(tokens[0])
    if not math.isfinite(value):
        raise ValueError("FEBio scalar is not finite")
    return value


def resolve_model(mesh: str, custom_model: Path | None) -> Path:
    model = custom_model if custom_model is not None else MESH_MODELS[mesh]
    model = model.expanduser().resolve()
    if not model.is_file():
        raise FileNotFoundError(f"FEBio model does not exist: {model}")
    return model


def run_smoke(args: argparse.Namespace) -> tuple[dict, int]:
    validate_numeric_inputs(
        args.young_modulus,
        args.poisson_ratio,
        args.timeout_seconds,
        args.omp_threads,
    )
    model = resolve_model(args.mesh, args.model)
    run_dir = args.run_dir.expanduser().resolve()
    if run_dir.exists():
        raise FileExistsError(f"refusing to reuse run directory: {run_dir}")

    solver: Path | None = None
    if not args.dry_run:
        solver = args.solver.expanduser().resolve()
        if not solver.is_file() or not os.access(solver, os.X_OK):
            raise FileNotFoundError(f"solver is not executable: {solver}")

    run_dir.mkdir(parents=True)
    staged_model = run_dir / "model.feb"
    shutil.copyfile(model, staged_model)
    parameter_file = run_dir / "parameter_run.feb"
    parameter_file.write_text(
        build_parameter_run_xml(args.young_modulus, args.poisson_ratio),
        encoding="utf-8",
    )

    command = [] if solver is None else [
        str(solver),
        "-i",
        staged_model.name,
        "-task=param_run",
        parameter_file.name,
        "-silent",
        "-nosplash",
        "-no_title",
    ]
    result = {
        "schema_version": "0.1",
        "kind": "BIOCAL_PARAMETER_VERTICAL_SLICE",
        "status": "DRY_RUN" if args.dry_run else "STARTED",
        "mesh": args.mesh if args.model is None else "custom",
        "source_model": str(model),
        "source_model_sha256": sha256(model),
        "staged_model_sha256": sha256(staged_model),
        "parameters": {
            "young_modulus": args.young_modulus,
            "poisson_ratio": args.poisson_ratio,
        },
        "requested_output": REACTION_FORCE_OUTPUT,
        "command": command,
        "timeout_seconds": args.timeout_seconds,
        "omp_threads": args.omp_threads,
    }

    exit_code = 0
    if not args.dry_run:
        env = os.environ.copy()
        env["OMP_NUM_THREADS"] = str(args.omp_threads)
        env["VECLIB_MAXIMUM_THREADS"] = str(args.omp_threads)
        started = time.perf_counter()
        try:
            completed = subprocess.run(
                command,
                cwd=run_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=args.timeout_seconds,
                check=False,
            )
            elapsed = time.perf_counter() - started
            (run_dir / "solver_stdout.txt").write_text(
                completed.stdout, encoding="utf-8"
            )
            (run_dir / "solver_stderr.txt").write_text(
                completed.stderr, encoding="utf-8"
            )
            result["elapsed_seconds"] = elapsed
            result["solver_exit_code"] = completed.returncode
            output_path = run_dir / "out.txt"
            if completed.returncode == 0 and output_path.is_file():
                result["reaction_force_x"] = parse_scalar_output(
                    output_path.read_text(encoding="utf-8")
                )
                result["status"] = "COMPLETED"
            else:
                result["status"] = "FAILED"
                result["failure"] = "nonzero exit or missing out.txt"
                exit_code = 1
        except subprocess.TimeoutExpired as exc:
            elapsed = time.perf_counter() - started
            (run_dir / "solver_stdout.txt").write_text(
                (exc.stdout or "") if isinstance(exc.stdout, str) else "",
                encoding="utf-8",
            )
            (run_dir / "solver_stderr.txt").write_text(
                (exc.stderr or "") if isinstance(exc.stderr, str) else "",
                encoding="utf-8",
            )
            result.update(
                status="TIMEOUT",
                elapsed_seconds=elapsed,
                failure=f"exceeded {args.timeout_seconds} seconds",
            )
            exit_code = 1

    result_path = run_dir / "result.json"
    result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result, exit_code


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", type=Path)
    parser.add_argument("--mesh", choices=sorted(MESH_MODELS), default="low")
    parser.add_argument("--model", type=Path, help="override the vendored mesh")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--young-modulus", type=float, default=1.0)
    parser.add_argument("--poisson-ratio", type=float, default=0.3)
    parser.add_argument("--timeout-seconds", type=float, default=60.0)
    parser.add_argument("--omp-threads", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if not args.dry_run and args.solver is None:
        parser.error("--solver is required unless --dry-run is set")
    return args


def main(argv: list[str] | None = None) -> int:
    try:
        result, exit_code = run_smoke(parse_args(argv))
    except (FileExistsError, FileNotFoundError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
