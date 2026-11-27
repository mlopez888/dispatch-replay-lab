import json
from pathlib import Path
import sys
import tempfile
import unittest

from scripts.replay_regression import compare_replays, render_report


def write_fixture(directory: Path, name: str, pickup_time: int, completion_time: int) -> Path:
    document = {
        "policy": "POLICY",
        "end_time": 10,
        "vehicles": [{"vehicle_id": "vehicle-1"}],
        "requests": [{
            "request_id": "request-1",
            "vehicle_id": "vehicle-1",
            "request_time": 0,
            "assignment_time": 0,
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
            scenario = directory / "scenario.csv"
            scenario.write_text("fixture\n")
            result = compare_replays(executable, executable, [scenario], ("first-available",))
            self.assertEqual(result["summary"]["cases_with_behavior_differences"], 0)
            self.assertEqual(result["summary"]["metric_flag_count"], 0)
            self.assertEqual(result["cases"][0]["behavioral_differences"], [])
            self.assertIn("Request behavior: identical.", render_report(result))

    def test_changed_fixture_reports_behavior_and_threshold_flag(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            baseline = write_fixture(directory, "baseline", 1, 9)
            candidate = write_fixture(directory, "candidate", 8, 9)
            scenario = directory / "scenario.csv"
            scenario.write_text("fixture\n")
            result = compare_replays(baseline, candidate, [scenario], ("nearest-available",))
            case = result["cases"][0]
            self.assertEqual(case["behavioral_differences"], [{
                "request_id": "request-1",
                "fields": {
                    "pickup_time": {"baseline": 1, "candidate": 8},
                },
            }])
            self.assertEqual([flag["metric"] for flag in case["metric_flags"]], [
                "median_wait_seconds",
            ])
            self.assertIn("| request-1 | pickup_time | 1 | 8 |", render_report(result))

    def test_behavior_difference_is_reported_below_metric_thresholds(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            baseline = write_fixture(directory, "baseline", 1, 3)
            candidate = write_fixture(directory, "candidate", 2, 3)
            scenario = directory / "scenario.csv"
            scenario.write_text("fixture\n")
            result = compare_replays(baseline, candidate, [scenario], ("first-available",))
            self.assertEqual(len(result["cases"][0]["behavioral_differences"]), 1)
            self.assertEqual(result["cases"][0]["metric_flags"], [])


if __name__ == "__main__":
    unittest.main()
