#!/usr/bin/env python3
"""Run reproducible end-to-end dispatch CLI benchmarks."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import time
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))

from benchmarks.workloads import WORKLOADS, write_workload  # noqa: E402
from evaluation.metrics import parse_simulator_output  # noqa: E402


POLICIES = ("first-available", "nearest-available")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator", type=Path, default=Path("build-release/dispatch_sim"))
    parser.add_argument("--scenario-dir", type=Path, default=Path("benchmarks/generated"))
    parser.add_argument("--output", type=Path, default=Path("results/milestone3/benchmarks.json"))
    parser.add_argument("--repetitions", type=int, default=7)
    parser.add_argument("--warmups", type=int, default=1)
    args = parser.parse_args()
    if args.repetitions < 2 or args.warmups < 0:
        parser.error("repetitions must be at least 2 and warmups must be nonnegative")

    simulator = args.simulator.resolve()
    if not simulator.is_file():
        parser.error(f"simulator not found: {simulator}")

    cases = []
    for workload in WORKLOADS:
        scenario_path, scenario_sha256 = write_workload(workload, args.scenario_dir)
        for policy in POLICIES:
            cases.append(_run_case(
                simulator, scenario_path, workload, scenario_sha256, policy,
                args.warmups, args.repetitions,
            ))
            stats = cases[-1]["runtime_seconds"]
            print(
                f"{workload.name:6s} {policy:17s} median={stats['median']:.6f}s "
                f"throughput={cases[-1]['throughput_requests_per_second']['median']:.0f} req/s"
            )

    result = {
        "schema_version": 1,
        "measured_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "benchmark_scope": "end-to-end CLI wall-clock time including scenario parsing, simulation, and JSON serialization",
        "simulated_time_note": "end_time and trip timestamps are model seconds and are not wall-clock measurements",
        "warmup_runs_per_case": args.warmups,
        "measured_runs_per_case": args.repetitions,
        "machine": _machine_details(),
        "build": _build_details(simulator),
        "cases": cases,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.output}")
    return 0


def _run_case(
    simulator: Path,
    scenario_path: Path,
    workload: Any,
    scenario_sha256: str,
    policy: str,
    warmups: int,
    repetitions: int,
) -> dict[str, Any]:
    hashes: set[str] = set()
    for _ in range(warmups):
        output, _ = _invoke(simulator, scenario_path, policy)
        _validate(output, workload.request_count, policy)
        hashes.add(hashlib.sha256(output).hexdigest())

    durations = []
    for _ in range(repetitions):
        output, elapsed = _invoke(simulator, scenario_path, policy)
        _validate(output, workload.request_count, policy)
        hashes.add(hashlib.sha256(output).hexdigest())
        durations.append(elapsed)
    if len(hashes) != 1:
        raise RuntimeError(f"nondeterministic simulator output for {workload.name}/{policy}")

    throughputs = [workload.request_count / duration for duration in durations]
    return {
        "workload": workload.name,
        "policy": policy,
        "request_count": workload.request_count,
        "vehicle_count": workload.vehicle_count,
        "grid_size": [workload.grid_size, workload.grid_size],
        "simulated_end_time_seconds": workload.end_time,
        "scenario_seed": workload.seed,
        "scenario_sha256": scenario_sha256,
        "output_sha256": next(iter(hashes)),
        "output_deterministic_across_runs": True,
        "runtime_samples_seconds": durations,
        "runtime_seconds": _summary(durations),
        "throughput_requests_per_second": _summary(throughputs),
    }


def _invoke(simulator: Path, scenario: Path, policy: str) -> tuple[bytes, float]:
    start = time.perf_counter_ns()
    completed = subprocess.run(
        [str(simulator), "--scenario", str(scenario), "--policy", policy],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    elapsed = (time.perf_counter_ns() - start) / 1_000_000_000
    return completed.stdout, elapsed


def _validate(output: bytes, request_count: int, policy: str) -> None:
    document = parse_simulator_output(output.decode("utf-8"))
    if document["policy"] != policy or len(document["requests"]) != request_count:
        raise RuntimeError("simulator output does not match benchmark input")


def _summary(samples: list[float]) -> dict[str, float]:
    mean = statistics.fmean(samples)
    standard_deviation = statistics.stdev(samples)
    return {
        "minimum": min(samples),
        "median": statistics.median(samples),
        "mean": mean,
        "maximum": max(samples),
        "sample_standard_deviation": standard_deviation,
        "coefficient_of_variation": standard_deviation / mean if mean else 0.0,
    }


def _build_details(simulator: Path) -> dict[str, Any]:
    cache_path = simulator.parent / "CMakeCache.txt"
    cache = cache_path.read_text(encoding="utf-8") if cache_path.exists() else ""
    values = {}
    for key in ("CMAKE_BUILD_TYPE", "CMAKE_CXX_COMPILER", "CMAKE_CXX_FLAGS_RELEASE"):
        match = re.search(rf"^{key}:[^=]*=(.*)$", cache, re.MULTILINE)
        values[key.lower()] = match.group(1) if match else None
    compiler = subprocess.run(
        [values["cmake_cxx_compiler"] or "c++", "--version"],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()[0]
    return {"cxx_standard": "C++17", "compiler_version": compiler, **values}


def _machine_details() -> dict[str, Any]:
    details = {
        "operating_system": platform.platform(),
        "architecture": platform.machine(),
        "logical_cpu_count": os.cpu_count(),
    }
    try:
        output = subprocess.run(
            ["system_profiler", "SPHardwareDataType"], check=True,
            capture_output=True, text=True,
        ).stdout
        for label, key in (("Model Name", "model_name"), ("Model Identifier", "model_identifier"),
                           ("Chip", "chip"), ("Total Number of Cores", "core_description"),
                           ("Memory", "memory")):
            match = re.search(rf"^\s*{re.escape(label)}:\s*(.+)$", output, re.MULTILINE)
            details[key] = match.group(1) if match else None
    except (OSError, subprocess.CalledProcessError):
        pass
    return details


if __name__ == "__main__":
    raise SystemExit(main())
