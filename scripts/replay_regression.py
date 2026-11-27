#!/usr/bin/env python3
"""Compare baseline and candidate dispatch executables on identical replays."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
from typing import Any, Sequence

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))

from evaluation.metrics import calculate_metrics, parse_simulator_output  # noqa: E402


POLICIES = ("first-available", "nearest-available")
BEHAVIOR_FIELDS = ("vehicle_id", "assignment_time", "pickup_time", "completion_time")
METRIC_ORDER = (
    "median_wait_seconds",
    "p95_wait_seconds",
    "assigned_by_end_time",
    "completed_by_end_time",
    "assigned_but_not_completed_by_end_time",
    "unserved_at_end_time",
    "vehicle_utilization",
    "busy_vehicle_seconds_within_horizon",
    "fleet_capacity_seconds_within_horizon",
    "request_count",
    "vehicle_count",
)
THRESHOLDS = {
    "median_wait_seconds_increase": 5,
    "p95_wait_seconds_increase": 10,
    "assigned_by_end_time_decrease": 2,
    "completed_by_end_time_decrease": 2,
    "assigned_but_not_completed_by_end_time_increase": 2,
    "unserved_at_end_time_increase": 2,
    "vehicle_utilization_absolute_change": 0.05,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--scenario", required=True, action="append", type=Path)
    parser.add_argument("--policy", action="append", choices=POLICIES)
    parser.add_argument("--output-dir", type=Path, default=Path("results/local/regression-replay"))
    args = parser.parse_args()

    for label, executable in (("baseline", args.baseline), ("candidate", args.candidate)):
        if not executable.is_file():
            parser.error(f"{label} executable not found: {executable}")
    for scenario in args.scenario:
        if not scenario.is_file():
            parser.error(f"scenario not found: {scenario}")

    policies = tuple(dict.fromkeys(args.policy or POLICIES))
    scenarios = sorted(dict.fromkeys(args.scenario), key=lambda path: str(path))
    result = compare_replays(args.baseline, args.candidate, scenarios, policies)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "results.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.output_dir / "report.md").write_text(render_report(result), encoding="utf-8")
    print(f"wrote {args.output_dir / 'results.json'}")
    print(f"wrote {args.output_dir / 'report.md'}")
    return 1 if (
        result["summary"]["cases_with_behavior_differences"]
        or result["summary"]["cases_with_metric_flags"]
    ) else 0


def compare_replays(
    baseline: Path,
    candidate: Path,
    scenarios: Sequence[Path],
    policies: tuple[str, ...] = POLICIES,
) -> dict[str, Any]:
    cases = []
    for scenario in sorted(scenarios, key=lambda path: str(path)):
        for policy in policies:
            baseline_output = _run(baseline, scenario, policy)
            candidate_output = _run(candidate, scenario, policy)
            cases.append(_compare_case(
                baseline_output,
                candidate_output,
                scenario,
                policy,
                _reproduce_command(baseline, candidate, scenario, policy),
            ))
    behavior_cases = sum(bool(case["behavioral_differences"]) for case in cases)
    metric_cases = sum(bool(case["metric_flags"]) for case in cases)
    return {
        "schema_version": 1,
        "baseline_executable": str(baseline),
        "candidate_executable": str(candidate),
        "thresholds": THRESHOLDS,
        "cases": cases,
        "summary": {
            "case_count": len(cases),
            "cases_with_behavior_differences": behavior_cases,
            "cases_with_metric_flags": metric_cases,
            "request_behavior_difference_count": sum(
                len(case["behavioral_differences"]) for case in cases
            ),
            "metric_flag_count": sum(len(case["metric_flags"]) for case in cases),
        },
    }


def _run(executable: Path, scenario: Path, policy: str) -> tuple[dict[str, Any], str]:
    completed = subprocess.run(
        [str(executable.resolve()), "--scenario", str(scenario), "--policy", policy],
        check=True,
        capture_output=True,
        text=True,
    )
    document = parse_simulator_output(completed.stdout)
    if document["policy"] != policy:
        raise RuntimeError(
            f"{executable} reported policy {document['policy']!r} when {policy!r} was requested"
        )
    return document, hashlib.sha256(completed.stdout.encode()).hexdigest()


def _compare_case(
    baseline_output: tuple[dict[str, Any], str],
    candidate_output: tuple[dict[str, Any], str],
    scenario: Path,
    policy: str,
    reproduce_command: str,
) -> dict[str, Any]:
    baseline, baseline_hash = baseline_output
    candidate, candidate_hash = candidate_output
    baseline_requests = {request["request_id"]: request for request in baseline["requests"]}
    candidate_requests = {request["request_id"]: request for request in candidate["requests"]}
    behavior = []
    for request_id in sorted(baseline_requests.keys() | candidate_requests.keys()):
        left = baseline_requests.get(request_id)
        right = candidate_requests.get(request_id)
        fields = {}
        if left is None or right is None:
            fields["request_presence"] = {
                "baseline": left is not None,
                "candidate": right is not None,
            }
        else:
            for field in BEHAVIOR_FIELDS:
                if left[field] != right[field]:
                    fields[field] = {"baseline": left[field], "candidate": right[field]}
        if fields:
            behavior.append({"request_id": request_id, "fields": fields})

    baseline_metrics = calculate_metrics(baseline)
    candidate_metrics = calculate_metrics(candidate)
    metric_comparison = {}
    for metric in METRIC_ORDER:
        left = baseline_metrics[metric]
        right = candidate_metrics[metric]
        metric_comparison[metric] = {
            "baseline": left,
            "candidate": right,
            "difference": None if left is None or right is None else right - left,
        }
    flags = _metric_flags(baseline_metrics, candidate_metrics)
    return {
        "scenario": str(scenario),
        "policy": policy,
        "baseline_output_sha256": baseline_hash,
        "candidate_output_sha256": candidate_hash,
        "behavioral_differences": behavior,
        "metrics": metric_comparison,
        "metric_flags": flags,
        "reproduce_command": reproduce_command,
    }


def _metric_flags(baseline: dict[str, Any], candidate: dict[str, Any]) -> list[dict[str, Any]]:
    rules = (
        ("median_wait_seconds", "increase", THRESHOLDS["median_wait_seconds_increase"]),
        ("p95_wait_seconds", "increase", THRESHOLDS["p95_wait_seconds_increase"]),
        ("assigned_by_end_time", "decrease", THRESHOLDS["assigned_by_end_time_decrease"]),
        ("completed_by_end_time", "decrease", THRESHOLDS["completed_by_end_time_decrease"]),
        ("assigned_but_not_completed_by_end_time", "increase",
         THRESHOLDS["assigned_but_not_completed_by_end_time_increase"]),
        ("unserved_at_end_time", "increase", THRESHOLDS["unserved_at_end_time_increase"]),
        ("vehicle_utilization", "absolute_change",
         THRESHOLDS["vehicle_utilization_absolute_change"]),
    )
    flags = []
    for metric, direction, threshold in rules:
        left = baseline[metric]
        right = candidate[metric]
        if (left is None) != (right is None):
            flags.append({
                "metric": metric,
                "rule": "nullability_change",
                "threshold": None,
                "baseline": left,
                "candidate": right,
                "difference": None,
            })
            continue
        if left is None:
            continue
        difference = right - left
        triggered = (
            (direction == "increase" and difference > threshold)
            or (direction == "decrease" and -difference > threshold)
            or (direction == "absolute_change" and abs(difference) > threshold)
        )
        if triggered:
            flags.append({
                "metric": metric,
                "rule": direction,
                "threshold": threshold,
                "baseline": left,
                "candidate": right,
                "difference": difference,
            })
    return flags


def _reproduce_command(baseline: Path, candidate: Path, scenario: Path, policy: str) -> str:
    return shlex.join([
        "python3", "scripts/replay_regression.py",
        "--baseline", str(baseline),
        "--candidate", str(candidate),
        "--scenario", str(scenario),
        "--policy", policy,
        "--output-dir", "results/local/regression-replay",
    ])


def render_report(result: dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        "# Release regression replay",
        "",
        f"Baseline: `{result['baseline_executable']}`  ",
        f"Candidate: `{result['candidate_executable']}`",
        "",
        f"Cases: {summary['case_count']} · behavioral differences: "
        f"{summary['request_behavior_difference_count']} requests in "
        f"{summary['cases_with_behavior_differences']} cases · metric flags: "
        f"{summary['metric_flag_count']} in {summary['cases_with_metric_flags']} cases",
        "",
        "Metric flags use strict thresholds: median wait increase > 5 s, p95 wait increase > 10 s, "
        "assigned or completed decrease > 2 requests, completes-later or unserved increase > 2 requests, "
        "or absolute utilization change > 0.05. A null/non-null change is always flagged. "
        "Behavioral differences are always reported and do not use thresholds.",
        "",
    ]
    for case in result["cases"]:
        lines.extend([
            f"## {case['scenario']} — {case['policy']}",
            "",
        ])
        if case["behavioral_differences"]:
            lines.extend([
                "### Request behavior differences",
                "",
                "| Request | Field | Baseline | Candidate |",
                "|---|---|---:|---:|",
            ])
            for difference in case["behavioral_differences"]:
                for field, values in difference["fields"].items():
                    lines.append(
                        f"| {difference['request_id']} | {field} | {_display(values['baseline'])} | "
                        f"{_display(values['candidate'])} |"
                    )
        else:
            lines.append("Request behavior: identical.")

        lines.extend([
            "",
            "### Service metrics",
            "",
            "| Metric | Baseline | Candidate | Candidate − baseline | Flag |",
            "|---|---:|---:|---:|---|",
        ])
        flagged = {flag["metric"] for flag in case["metric_flags"]}
        for metric in METRIC_ORDER:
            values = case["metrics"][metric]
            lines.append(
                f"| {metric} | {_display(values['baseline'])} | {_display(values['candidate'])} | "
                f"{_display(values['difference'])} | {'yes' if metric in flagged else 'no'} |"
            )
        lines.extend([
            "",
            "Reproduce:",
            "",
            "```sh",
            case["reproduce_command"],
            "```",
            "",
        ])
    return "\n".join(lines)


def _display(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, float):
        return f"{value:.6g}"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


if __name__ == "__main__":
    raise SystemExit(main())
