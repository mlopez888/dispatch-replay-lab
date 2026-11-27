#!/usr/bin/env python3
"""Compare baseline and candidate dispatch executables on identical replays."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import shlex
import subprocess
import sys
from typing import Any, Optional, Sequence

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))

from evaluation.metrics import calculate_metrics, parse_simulator_output  # noqa: E402


POLICIES = ("first-available", "nearest-available")
BEHAVIOR_FIELDS = (
    "request_time", "vehicle_id", "assignment_time", "pickup_time", "completion_time",
)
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
DEFAULT_THRESHOLDS = {
    "median_wait_seconds_increase": 5,
    "p95_wait_seconds_increase": 10,
    "assigned_by_end_time_decrease": 2,
    "completed_by_end_time_decrease": 2,
    "assigned_but_not_completed_by_end_time_increase": 2,
    "unserved_at_end_time_increase": 2,
    "vehicle_utilization_absolute_change": 0.05,
}
THRESHOLD_OPTIONS = (
    ("--median-wait-increase", "median_wait_seconds_increase"),
    ("--p95-wait-increase", "p95_wait_seconds_increase"),
    ("--assigned-decrease", "assigned_by_end_time_decrease"),
    ("--completed-decrease", "completed_by_end_time_decrease"),
    ("--completes-later-increase", "assigned_but_not_completed_by_end_time_increase"),
    ("--unserved-increase", "unserved_at_end_time_increase"),
    ("--utilization-change", "vehicle_utilization_absolute_change"),
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--scenario", required=True, action="append", type=Path)
    parser.add_argument("--policy", action="append", choices=POLICIES)
    parser.add_argument("--output-dir", type=Path, default=Path("results/local/regression-replay"))
    parser.add_argument("--median-wait-increase", type=_nonnegative_float,
                        default=DEFAULT_THRESHOLDS["median_wait_seconds_increase"])
    parser.add_argument("--p95-wait-increase", type=_nonnegative_float,
                        default=DEFAULT_THRESHOLDS["p95_wait_seconds_increase"])
    parser.add_argument("--assigned-decrease", type=_nonnegative_int,
                        default=DEFAULT_THRESHOLDS["assigned_by_end_time_decrease"])
    parser.add_argument("--completed-decrease", type=_nonnegative_int,
                        default=DEFAULT_THRESHOLDS["completed_by_end_time_decrease"])
    parser.add_argument("--completes-later-increase", type=_nonnegative_int,
                        default=DEFAULT_THRESHOLDS[
                            "assigned_but_not_completed_by_end_time_increase"])
    parser.add_argument("--unserved-increase", type=_nonnegative_int,
                        default=DEFAULT_THRESHOLDS["unserved_at_end_time_increase"])
    parser.add_argument("--utilization-change", type=_nonnegative_float,
                        default=DEFAULT_THRESHOLDS["vehicle_utilization_absolute_change"])
    args = parser.parse_args()

    for label, executable in (("baseline", args.baseline), ("candidate", args.candidate)):
        if not executable.is_file():
            parser.error(f"{label} executable not found: {executable}")
    for scenario in args.scenario:
        if not scenario.is_file():
            parser.error(f"scenario not found: {scenario}")

    policies = tuple(dict.fromkeys(args.policy or POLICIES))
    scenarios = sorted(dict.fromkeys(args.scenario), key=lambda path: str(path))
    thresholds = {
        "median_wait_seconds_increase": args.median_wait_increase,
        "p95_wait_seconds_increase": args.p95_wait_increase,
        "assigned_by_end_time_decrease": args.assigned_decrease,
        "completed_by_end_time_decrease": args.completed_decrease,
        "assigned_but_not_completed_by_end_time_increase": args.completes_later_increase,
        "unserved_at_end_time_increase": args.unserved_increase,
        "vehicle_utilization_absolute_change": args.utilization_change,
    }
    result = compare_replays(args.baseline, args.candidate, scenarios, policies, thresholds)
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
        or result["summary"]["cases_with_input_contract_differences"]
    ) else 0


def compare_replays(
    baseline: Path,
    candidate: Path,
    scenarios: Sequence[Path],
    policies: tuple[str, ...] = POLICIES,
    thresholds: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    effective_thresholds = dict(DEFAULT_THRESHOLDS if thresholds is None else thresholds)
    _validate_thresholds(effective_thresholds)
    cases = []
    for scenario in sorted(scenarios, key=lambda path: str(path)):
        contract = _load_scenario_contract(scenario)
        for policy in policies:
            baseline_output = _run(baseline, scenario, policy)
            candidate_output = _run(candidate, scenario, policy)
            cases.append(_compare_case(
                baseline_output,
                candidate_output,
                scenario,
                policy,
                contract,
                effective_thresholds,
                _reproduce_command(
                    baseline, candidate, scenario, policy, effective_thresholds),
            ))
    behavior_cases = sum(bool(case["behavioral_differences"]) for case in cases)
    metric_cases = sum(bool(case["metric_flags"]) for case in cases)
    contract_cases = sum(bool(case["input_contract_differences"]) for case in cases)
    return {
        "schema_version": 2,
        "baseline_executable": str(baseline),
        "candidate_executable": str(candidate),
        "baseline_executable_sha256": _sha256_file(baseline),
        "candidate_executable_sha256": _sha256_file(candidate),
        "thresholds": effective_thresholds,
        "cases": cases,
        "summary": {
            "case_count": len(cases),
            "cases_with_behavior_differences": behavior_cases,
            "cases_with_metric_flags": metric_cases,
            "cases_with_input_contract_differences": contract_cases,
            "input_contract_difference_count": sum(
                len(case["input_contract_differences"]) for case in cases
            ),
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
    contract: dict[str, Any],
    thresholds: dict[str, Any],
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
    flags = _metric_flags(baseline_metrics, candidate_metrics, thresholds)
    return {
        "scenario": str(scenario),
        "policy": policy,
        "baseline_output_sha256": baseline_hash,
        "candidate_output_sha256": candidate_hash,
        "input_contract_differences": _input_contract_differences(
            contract, baseline, candidate
        ),
        "behavioral_differences": behavior,
        "metrics": metric_comparison,
        "metric_flags": flags,
        "reproduce_command": reproduce_command,
    }


def _metric_flags(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    thresholds: dict[str, Any],
) -> list[dict[str, Any]]:
    rules = (
        ("median_wait_seconds", "increase", thresholds["median_wait_seconds_increase"]),
        ("p95_wait_seconds", "increase", thresholds["p95_wait_seconds_increase"]),
        ("assigned_by_end_time", "decrease", thresholds["assigned_by_end_time_decrease"]),
        ("completed_by_end_time", "decrease", thresholds["completed_by_end_time_decrease"]),
        ("assigned_but_not_completed_by_end_time", "increase",
         thresholds["assigned_but_not_completed_by_end_time_increase"]),
        ("unserved_at_end_time", "increase", thresholds["unserved_at_end_time_increase"]),
        ("vehicle_utilization", "absolute_change",
         thresholds["vehicle_utilization_absolute_change"]),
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


def _reproduce_command(
    baseline: Path,
    candidate: Path,
    scenario: Path,
    policy: str,
    thresholds: dict[str, Any],
) -> str:
    command = [
        "python3", "scripts/replay_regression.py",
        "--baseline", str(baseline),
        "--candidate", str(candidate),
        "--scenario", str(scenario),
        "--policy", policy,
        "--output-dir", "results/local/regression-replay",
    ]
    for option, key in THRESHOLD_OPTIONS:
        command.extend((option, str(thresholds[key])))
    return shlex.join(command)


def render_report(result: dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        "# Release regression replay",
        "",
        f"- Baseline: `{result['baseline_executable']}`",
        f"- Baseline executable SHA-256: `{result['baseline_executable_sha256']}`",
        f"- Candidate: `{result['candidate_executable']}`",
        f"- Candidate executable SHA-256: `{result['candidate_executable_sha256']}`",
        "",
        f"Cases: {summary['case_count']} · request behavior differences: "
        f"{summary['request_behavior_difference_count']} across "
        f"{summary['cases_with_behavior_differences']} cases · metric flags: "
        f"{summary['metric_flag_count']} in {summary['cases_with_metric_flags']} cases · "
        f"input contract differences: {summary['input_contract_difference_count']} in "
        f"{summary['cases_with_input_contract_differences']} cases",
        "",
        "## Effective metric thresholds",
        "",
        "| Threshold | Value |",
        "|---|---:|",
        *[
            f"| {key} | {_display(result['thresholds'][key])} |"
            for key in DEFAULT_THRESHOLDS
        ],
        "",
        "Metric comparisons use strict thresholds (equality does not flag). A null/non-null "
        "change is always flagged. Exact request behavior and scenario input contract "
        "differences are always reported and do not use thresholds.",
        "",
    ]
    for case in result["cases"]:
        lines.extend([
            f"## {case['scenario']} — {case['policy']}",
            "",
        ])
        if case["input_contract_differences"]:
            lines.extend([
                "### Scenario input contract differences",
                "",
                "| Field | Expected from scenario | Baseline | Candidate |",
                "|---|---:|---:|---:|",
            ])
            for difference in case["input_contract_differences"]:
                lines.append(
                    f"| {difference['field']} | {_display(difference['expected'])} | "
                    f"{_display(difference['baseline'])} | "
                    f"{_display(difference['candidate'])} |"
                )
        else:
            lines.append("Scenario input contract: identical to supplied scenario.")

        lines.append("")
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
    if isinstance(value, (list, dict)):
        return json.dumps(value, sort_keys=True, separators=(",", ":"))
    return str(value)


def _load_scenario_contract(path: Path) -> dict[str, Any]:
    end_time = None
    vehicle_ids = []
    request_times = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        fields = [field.strip() for field in line.split(",")]
        record = fields[0]
        try:
            if record == "end_time":
                if len(fields) != 2 or end_time is not None:
                    raise ValueError("expected exactly one value and one end_time record")
                end_time = int(fields[1])
            elif record == "vehicle":
                if len(fields) != 4:
                    raise ValueError("vehicle record must have four fields")
                vehicle_ids.append(fields[1])
            elif record == "request":
                if len(fields) != 7:
                    raise ValueError("request record must have seven fields")
                if fields[1] in request_times:
                    raise ValueError(f"duplicate request ID {fields[1]!r}")
                request_times[fields[1]] = int(fields[2])
            elif record != "grid":
                raise ValueError(f"unknown record type {record!r}")
        except ValueError as error:
            raise ValueError(f"{path}:{line_number}: {error}") from error
    if end_time is None:
        raise ValueError(f"{path}: missing end_time record")
    if len(vehicle_ids) != len(set(vehicle_ids)):
        raise ValueError(f"{path}: duplicate vehicle ID")
    return {
        "end_time": end_time,
        "vehicle_ids": sorted(vehicle_ids),
        "request_times": request_times,
    }


def _input_contract_differences(
    contract: dict[str, Any],
    baseline: dict[str, Any],
    candidate: dict[str, Any],
) -> list[dict[str, Any]]:
    differences = []
    expected_vehicle_ids = contract["vehicle_ids"]
    expected_request_ids = sorted(contract["request_times"])
    baseline_vehicle_ids = sorted(vehicle["vehicle_id"] for vehicle in baseline["vehicles"])
    candidate_vehicle_ids = sorted(vehicle["vehicle_id"] for vehicle in candidate["vehicles"])
    baseline_requests = {request["request_id"]: request for request in baseline["requests"]}
    candidate_requests = {request["request_id"]: request for request in candidate["requests"]}
    baseline_request_ids = sorted(baseline_requests)
    candidate_request_ids = sorted(candidate_requests)

    values = (
        ("end_time", contract["end_time"], baseline["end_time"], candidate["end_time"]),
        ("fleet_ids", expected_vehicle_ids, baseline_vehicle_ids, candidate_vehicle_ids),
        ("request_ids", expected_request_ids, baseline_request_ids, candidate_request_ids),
    )
    for field, expected, left, right in values:
        if left != expected or right != expected:
            differences.append({
                "field": field, "expected": expected, "baseline": left, "candidate": right,
            })
    for request_id in expected_request_ids:
        expected = contract["request_times"][request_id]
        left = baseline_requests.get(request_id, {}).get("request_time")
        right = candidate_requests.get(request_id, {}).get("request_time")
        if left != expected or right != expected:
            differences.append({
                "field": f"request_time:{request_id}",
                "expected": expected,
                "baseline": left,
                "candidate": right,
            })
    return differences


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as executable:
        for chunk in iter(lambda: executable.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_thresholds(thresholds: dict[str, Any]) -> None:
    if set(thresholds) != set(DEFAULT_THRESHOLDS):
        missing = sorted(set(DEFAULT_THRESHOLDS) - set(thresholds))
        extra = sorted(set(thresholds) - set(DEFAULT_THRESHOLDS))
        raise ValueError(f"invalid threshold keys; missing={missing}, extra={extra}")
    count_keys = {
        "assigned_by_end_time_decrease", "completed_by_end_time_decrease",
        "assigned_but_not_completed_by_end_time_increase", "unserved_at_end_time_increase",
    }
    for key, value in thresholds.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"threshold {key} must be numeric")
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"threshold {key} must be finite and nonnegative")
        if key in count_keys and not isinstance(value, int):
            raise ValueError(f"threshold {key} must be an integer")


def _nonnegative_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a number") from error
    if not math.isfinite(parsed) or parsed < 0:
        raise argparse.ArgumentTypeError("must be finite and nonnegative")
    return parsed


def _nonnegative_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be nonnegative")
    return parsed


if __name__ == "__main__":
    raise SystemExit(main())
