import tempfile
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from scripts.generate_results_figure import generate_figure


ROOT = Path(__file__).resolve().parents[2]


class ResultsFigureTests(unittest.TestCase):
    def test_figure_is_valid_static_svg_with_committed_values(self):
        svg = generate_figure(
            ROOT / "results/milestone2/results.json",
            ROOT / "results/milestone3/baseline.json",
            ROOT / "results/milestone3/benchmarks.json",
        )
        root = ET.fromstring(svg)
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertNotIn("<script", svg)
        self.assertIn("median 12.5 s · p95 24 s", svg)
        self.assertIn("Both: 10 assigned · 7 completed by horizon · 3 complete later · 40 unserved", svg)
        self.assertIn("303.6 ms", svg)
        self.assertIn("129.6 ms", svg)
        self.assertIn("57.3% lower median runtime", svg)

    def test_checked_in_figure_matches_generator(self):
        expected = generate_figure(
            ROOT / "results/milestone2/results.json",
            ROOT / "results/milestone3/baseline.json",
            ROOT / "results/milestone3/benchmarks.json",
        )
        self.assertEqual((ROOT / "docs/results-figure.svg").read_text(), expected)


if __name__ == "__main__":
    unittest.main()
