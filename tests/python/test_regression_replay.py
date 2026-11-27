import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.replay_regression import (
    DEFAULT_THRESHOLDS,
    _nonnegative_float,
    _nonnegative_int,
    compare_replays,
    render_report,
)


def write_scenario(directory: Path) -> Path:
    scenario = directory / "scenario.scenario"
    scenario.write_text(
        "grid,10,10\n"
        "end_time,10\n"
        "vehicle,vehicle-1,0,0\n"
        "request,request-1,0,0,0,1,0\n",
        encoding="utf-8",
    )
    return scenario


def write_fixture(
    directory: Path,
    name: str,
    pickup_time: int,
    completion_time: int,
    *,
    request_time: int = 0,
    assignment_time: int = 0,
    end_time: int = 10,
    vehicle_id: str = "vehicle-1",
    request_id: str = "request-1",
) -> Path:
    document = {
        "policy": "POLICY",
        "end_time": end_time,
        "vehicles": [{"vehicle_id": vehicle_id}],
        "requests": [{
            "request_id": request_id,
            "vehicle_id": vehicle_id,
            "request_time": request_time,
            "assignment_time": assignment_time,
            "pickup_time": pickup_time,
            "completion_time": completion_time,
        }],
    }
    script = directory / name
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"document = {document!r}\n"
        "document['policy'] = sys.argv[sys.argv.index('--policy') + 1]\n"
        "print(json.dumps(document, sort_keys=True))\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return script


class RegressionReplayTests(unittest.TestCase):
    def test_identical_executable_has_no_differences(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            executable = write_fixture(directory, "simulator", 1, 2)
            scenario = write_scenario(directory)
            result = compare_replays(executable, executable, [scenario], ("first-available",))
            self.assertEqual(result["summary"]["cases_with_behavior_differences"], 0)
            self.assertEqual(result["summary"]["cases_with_input_contract_differences"], 0)
            self.assertEqual(result["summary"]["metric_flag_count"], 0)
            self.assertEqual(result["cases"][0]["behavioral_differences"], [])
            self.assertEqual(
                result["baseline_executable_sha256"], result["candidate_executable_sha256"]
            )
            report = render_report(result)
            self.assertIn("Request behavior: identical.", report)
            self.assertIn("Scenario input contract: identical", report)
            self.assertIn(result["baseline_executable_sha256"], report)

    def test_changed_fixture_reports_behavior_and_threshold_flag(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            baseline = write_fixture(directory, "baseline", 1, 9)
            candidate = write_fixture(directory, "candidate", 8, 9)
            scenario = write_scenario(directory)
            result = compare_replays(baseline, candidate, [scenario], ("nearest-available",))
            case = result["cases"][0]
            self.assertEqual(case["behavioral_differences"], [{
                "request_id": "request-1",
                "fields": {"pickup_time": {"baseline": 1, "candidate": 8}},
            }])
            self.assertEqual([flag["metric"] for flag in case["metric_flags"]], [
                "median_wait_seconds",
            ])
            self.assertIn("| request-1 | pickup_time | 1 | 8 |", render_report(result))

    def test_request_time_change_is_exact_difference_below_metric_thresholds(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            baseline = write_fixture(
                directory, "baseline", 2, 3, request_time=0, assignment_time=1
            )
            candidate = write_fixture(
                directory, "candidate", 2, 3, request_time=1, assignment_time=1
            )
            scenario = write_scenario(directory)
            result = compare_replays(baseline, candidate, [scenario], ("first-available",))
            case = result["cases"][0]
            self.assertEqual(case["behavioral_differences"][0]["fields"], {
                "request_time": {"baseline": 0, "candidate": 1},
            })
            self.assertEqual(case["metric_flags"], [])
            self.assertEqual(case["input_contract_differences"], [{
                "field": "request_time:request-1",
                "expected": 0,
                "baseline": 0,
                "candidate": 1,
            }])

    def test_changed_horizon_is_input_contract_difference(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            baseline = write_fixture(directory, "baseline", 1, 2)
            candidate = write_fixture(directory, "candidate", 1, 2, end_time=11)
            result = compare_replays(
                baseline, candidate, [write_scenario(directory)], ("first-available",)
            )
            self.assertEqual(result["cases"][0]["input_contract_differences"][0], {
                "field": "end_time", "expected": 10, "baseline": 10, "candidate": 11,
            })

    def test_changed_fleet_ids_are_input_contract_difference(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            baseline = write_fixture(directory, "baseline", 1, 2)
            candidate = write_fixture(
                directory, "candidate", 1, 2, vehicle_id="vehicle-2"
            )
            result = compare_replays(
                baseline, candidate, [write_scenario(directory)], ("first-available",)
            )
            self.assertIn({
                "field": "fleet_ids",
                "expected": ["vehicle-1"],
                "baseline": ["vehicle-1"],
                "candidate": ["vehicle-2"],
            }, result["cases"][0]["input_contract_differences"])

    def test_changed_request_ids_are_input_contract_difference(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            baseline = write_fixture(directory, "baseline", 1, 2)
            candidate = write_fixture(
                directory, "candidate", 1, 2, request_id="request-2"
            )
            result = compare_replays(
                baseline, candidate, [write_scenario(directory)], ("first-available",)
            )
            self.assertIn({
                "field": "request_ids",
                "expected": ["request-1"],
                "baseline": ["request-1"],
                "candidate": ["request-2"],
            }, result["cases"][0]["input_contract_differences"])

    def test_changed_fixture_cli_exits_nonzero(self):
        repository = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temporary:
            completed = subprocess.run([
                sys.executable,
                str(repository / "scripts/replay_regression.py"),
                "--baseline", str(repository / "tests/fixtures/regression/baseline_simulator.py"),
                "--candidate", str(repository / "tests/fixtures/regression/candidate_simulator.py"),
                "--scenario", str(repository / "tests/fixtures/regression/changed.scenario"),
                "--policy", "first-available",
                "--output-dir", temporary,
            ], capture_output=True, text=True, cwd=repository)
            self.assertEqual(completed.returncode, 1, completed.stderr)

    def test_custom_threshold_changes_flag_and_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            baseline = write_fixture(directory, "baseline", 1, 9)
            candidate = write_fixture(directory, "candidate", 8, 9)
            thresholds = dict(DEFAULT_THRESHOLDS)
            thresholds["median_wait_seconds_increase"] = 10.0
            result = compare_replays(
                baseline, candidate, [write_scenario(directory)],
                ("first-available",), thresholds,
            )
            self.assertEqual(result["cases"][0]["metric_flags"], [])
            self.assertEqual(result["thresholds"]["median_wait_seconds_increase"], 10.0)
            self.assertIn("--median-wait-increase 10.0", result["cases"][0]["reproduce_command"])
            self.assertIn("| median_wait_seconds_increase | 10 |", render_report(result))

    def test_threshold_argument_validation(self):
        for value in ("-1", "nan", "inf"):
            with self.subTest(value=value):
                with self.assertRaises(argparse.ArgumentTypeError):
                    _nonnegative_float(value)
        with self.assertRaises(argparse.ArgumentTypeError):
            _nonnegative_int("-1")


if __name__ == "__main__":
    unittest.main()
