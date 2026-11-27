import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]


class ReadmeResultTests(unittest.TestCase):
    def test_service_claims_match_committed_metrics(self):
        results = json.loads((ROOT / "results/milestone2/results.json").read_text())
        scenarios = {scenario["name"]: scenario["policies"] for scenario in results["scenarios"]}
        readme = (ROOT / "README.md").read_text()

        balanced_first = scenarios["balanced"]["first-available"]
        balanced_nearest = scenarios["balanced"]["nearest-available"]
        self.assertIn(
            f"from **{balanced_first['median_wait_seconds']:.1f} s to "
            f"{balanced_nearest['median_wait_seconds']:.1f} s**",
            readme,
        )
        self.assertIn(
            f"from **{balanced_first['p95_wait_seconds']} s to "
            f"{balanced_nearest['p95_wait_seconds']} s**",
            readme,
        )
        self.assertEqual(balanced_first["unserved_at_end_time"], balanced_nearest["unserved_at_end_time"])
        self.assertIn(f"**{balanced_first['unserved_at_end_time']} requests unserved**", readme)

        overloaded = scenarios["overloaded"]
        self.assertEqual(
            overloaded["first-available"]["unserved_at_end_time"],
            overloaded["nearest-available"]["unserved_at_end_time"],
        )
        self.assertIn(
            f"**{overloaded['first-available']['unserved_at_end_time']} of "
            f"{overloaded['first-available']['request_count']} requests unserved**",
            readme,
        )

    def test_performance_claims_match_committed_medians(self):
        baseline = json.loads((ROOT / "results/milestone3/baseline.json").read_text())
        optimized = json.loads((ROOT / "results/milestone3/benchmarks.json").read_text())
        before = {(case["workload"], case["policy"]): case for case in baseline["cases"]}
        after = {(case["workload"], case["policy"]): case for case in optimized["cases"]}
        readme = (ROOT / "README.md").read_text()
        for policy in ("first-available", "nearest-available"):
            before_ms = before[("large", policy)]["runtime_seconds"]["median"] * 1000
            after_ms = after[("large", policy)]["runtime_seconds"]["median"] * 1000
            self.assertIn(f"**{before_ms:.1f} ms to {after_ms:.1f} ms**", readme)


if __name__ == "__main__":
    unittest.main()
