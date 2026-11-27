import tempfile
from pathlib import Path
import unittest

from benchmarks.workloads import Workload, write_workload
from scripts.run_benchmarks import _summary


class WorkloadTests(unittest.TestCase):
    def test_fixed_seed_workload_is_reproducible(self):
        workload = Workload("test", 3, 2, 1234, 10, 100)
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            first_path, first_hash = write_workload(workload, Path(first))
            second_path, second_hash = write_workload(workload, Path(second))
            self.assertEqual(first_hash, second_hash)
            self.assertEqual(first_path.read_bytes(), second_path.read_bytes())
            records = [line for line in first_path.read_text().splitlines() if line and not line.startswith("#")]
            self.assertEqual(sum(line.startswith("vehicle,") for line in records), 2)
            self.assertEqual(sum(line.startswith("request,") for line in records), 3)

    def test_summary_reports_sample_variability(self):
        summary = _summary([1.0, 2.0, 3.0])
        self.assertEqual(summary["minimum"], 1.0)
        self.assertEqual(summary["median"], 2.0)
        self.assertEqual(summary["mean"], 2.0)
        self.assertEqual(summary["maximum"], 3.0)
        self.assertEqual(summary["sample_standard_deviation"], 1.0)
        self.assertEqual(summary["coefficient_of_variation"], 0.5)


if __name__ == "__main__":
    unittest.main()
