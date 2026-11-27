#!/usr/bin/env python3
"""Run fixed-seed scenarios through both policies and write milestone 2 reports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))

from evaluation.metrics import calculate_metrics, parse_simulator_output  # noqa: E402
from evaluation.scenarios import EVALUATION_SEED, write_scenarios  # noqa: E402


POLICIES = ("first-available", "nearest-available")
THRESHOLDS = {
    "median_wait_seconds": 5,
    "p95_wait_seconds": 10,
    "unserved_at_end_time": 2,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator", type=Path, default=Path("build/dispatch_sim"))
    parser.add_argument("--scenario-dir", type=Path, default=Path("scenarios/evaluation"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/milestone2"))
    args = parser.parse_args()

    simulator = args.simulator.resolve()
    if not simulator.is_file():
        parser.error(f"simulator not found: {simulator}")

    scenarios = write_scenarios(args.scenario_dir, EVALUATION_SEED)
    scenario_results = []
    comparisons = []
    for scenario in scenarios:
        policies: dict[str, Any] = {}
        scenario_path = args.scenario_dir / f"{scenario.name}.scenario"
        for policy in POLICIES:
            completed = subprocess.run(
                [str(simulator), "--scenario", str(scenario_path), "--policy", policy],
                check=True,
                capture_output=True,
                text=True,
            )
            document = parse_simulator_output(completed.stdout)
            policies[policy] = calculate_metrics(document)
        scenario_results.append({
            "name": scenario.name,
            "description": scenario.description,
            "assumptions": scenario.assumptions,
            "scenario_file": f"{scenario.name}.scenario",
            "end_time": scenario.end_time,
            "policies": policies,
        })
        comparisons.append(_compare(scenario.name, policies))

    results = {
        "schema_version": 1,
        "evaluation_seed": EVALUATION_SEED,
        "policies": list(POLICIES),
        "metric_definitions": {
            "wait_population": "requests assigned by end_time, including pickups after end_time",
            "p95_method": "nearest-rank percentile",
            "completed_by_end_time": "completion_time <= end_time",
            "assigned_but_not_completed_by_end_time": "assigned by end_time with completion_time > end_time",
            "unserved_at_end_time": "no vehicle assignment by end_time",
            "vehicle_utilization": "sum of assignment-to-completion busy time clipped to [0,end_time], divided by fleet_size*end_time",
        },
        "regression_thresholds": {
            "median_wait_seconds_difference_greater_than": THRESHOLDS["median_wait_seconds"],
            "p95_wait_seconds_difference_greater_than": THRESHOLDS["p95_wait_seconds"],
            "unserved_request_difference_greater_than": THRESHOLDS["unserved_at_end_time"],
        },
        "scenarios": scenario_results,
        "comparisons": comparisons,
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "results.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.output_dir / "report.md").write_text(_render_report(results), encoding="utf-8")
    print(f"wrote {args.output_dir / 'results.json'}")
    print(f"wrote {args.output_dir / 'report.md'}")
    return 0


def _compare(scenario: str, policies: dict[str, dict[str, Any]]) -> dict[str, Any]:
    first = policies["first-available"]
    nearest = policies["nearest-available"]
    differences = {
        key: _difference(first[key], nearest[key])
        for key in THRESHOLDS
    }
    flags = []
    for policy, other in (("first-available", "nearest-available"),
                          ("nearest-available", "first-available")):
        for metric, threshold in THRESHOLDS.items():
            policy_value = policies[policy][metric]
            other_value = policies[other][metric]
            if policy_value is None or other_value is None:
                continue
            difference = policy_value - other_value
            if difference > threshold:
                flags.append({
                    "policy": policy,
                    "compared_to": other,
                    "metric": metric,
                    "policy_value": policy_value,
                    "other_value": other_value,
                    "difference": difference,
                    "threshold": threshold,
                })
    return {
        "scenario": scenario,
        "first_available_minus_nearest_available": differences,
        "regression_flags": flags,
    }


def _difference(left: Any, right: Any) -> Any:
    return None if left is None or right is None else left - right


def _render_report(results: dict[str, Any]) -> str:
    lines = [
        "# Milestone 2 policy comparison",
        "",
        f"Fixed evaluation seed: `{results['evaluation_seed']}`. Values are deterministic model outputs, not statistical significance claims.",
        "",
        "| Scenario | Policy | Median wait (s) | p95 wait (s) | Assigned | Completed by horizon | Completes later | Unserved | Utilization |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for scenario in results["scenarios"]:
        for policy in POLICIES:
            metric = scenario["policies"][policy]
            lines.append(
                f"| {scenario['name']} | {policy} | {_number(metric['median_wait_seconds'])} | "
                f"{_number(metric['p95_wait_seconds'])} | {metric['assigned_by_end_time']} | "
                f"{metric['completed_by_end_time']} | {metric['assigned_but_not_completed_by_end_time']} | "
                f"{metric['unserved_at_end_time']} | "
                f"{_percent(metric['vehicle_utilization'])} |"
            )

    lines.extend(["", "## Scenario assumptions", ""])
    for scenario in results["scenarios"]:
        lines.append(f"- **{scenario['name']}:** {scenario['assumptions']}")

    lines.extend(["", "## Regression threshold checks", ""])
    flags = [flag for comparison in results["comparisons"] for flag in comparison["regression_flags"]]
    if not flags:
        lines.append("No policy exceeded the other by a configured threshold.")
    else:
        for comparison in results["comparisons"]:
            for flag in comparison["regression_flags"]:
                lines.append(
                    f"- **{comparison['scenario']}:** `{flag['policy']}` {_metric_label(flag['metric'])} was "
                    f"{_number(flag['policy_value'])} versus {_number(flag['other_value'])} for "
                    f"`{flag['compared_to']}` (difference {_number(flag['difference'])}; flag when "
                    f"difference > {_number(flag['threshold'])})."
                )
    lines.extend([
        "",
        "Thresholds are differences greater than 5 seconds for median wait, 10 seconds for p95 wait, or 2 requests for unserved demand. They are practical regression indicators only.",
        "",
        "Wait statistics include every request assigned by `end_time`, even if pickup or completion is later. Completion counts include only `completion_time <= end_time`. Utilization includes deadhead and passenger time, clips each assigned busy interval to the replay horizon, and divides by total fleet-seconds.",
        "",
    ])
    return "\n".join(lines)


def _number(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and not value.is_integer():
        return f"{value:.1f}"
    return str(int(value))


def _percent(value: Any) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _metric_label(metric: str) -> str:
    return {
        "median_wait_seconds": "median wait",
        "p95_wait_seconds": "p95 wait",
        "unserved_at_end_time": "unserved count",
    }[metric]


if __name__ == "__main__":
    raise SystemExit(main())
