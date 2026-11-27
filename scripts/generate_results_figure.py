#!/usr/bin/env python3
"""Generate the README results figure from committed milestone JSON."""

from __future__ import annotations

import argparse
from html import escape
import json
from pathlib import Path
from typing import Any


POLICIES = ("first-available", "nearest-available")
POLICY_LABELS = {"first-available": "First available", "nearest-available": "Nearest available"}
POLICY_COLORS = {"first-available": "#D97706", "nearest-available": "#2563EB"}


def generate_figure(evaluation_path: Path, baseline_path: Path, optimized_path: Path) -> str:
    evaluation = json.loads(evaluation_path.read_text(encoding="utf-8"))
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    optimized = json.loads(optimized_path.read_text(encoding="utf-8"))

    scenarios = evaluation["scenarios"]
    before = _case_map(baseline)
    after = _case_map(optimized)
    large_key = ("large", "first-available")
    request_count = before[large_key]["request_count"]
    vehicle_count = before[large_key]["vehicle_count"]

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1200" viewBox="0 0 1200 1200" role="img" aria-labelledby="title desc">',
        '<title id="title">Dispatch policy outcomes and measured queue optimization</title>',
        '<desc id="desc">Passenger wait and request outcomes for three fixed-seed scenarios, plus before and after runtime for a fifty-thousand request benchmark.</desc>',
        '<rect width="1200" height="720" fill="#FFFFFF"/>',
        '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;fill:#172033}.title{font-size:28px;font-weight:600}.subtitle{font-size:15px;fill:#526176}.panel{font-size:19px;font-weight:600}.label{font-size:14px}.small{font-size:12px;fill:#526176}.value{font-size:13px;font-weight:600}.axis{stroke:#CBD5E1;stroke-width:1}.divider{stroke:#E2E8F0;stroke-width:1}.median{fill:#FFFFFF;stroke:#172033;stroke-width:2}</style>',
        '<text class="title" x="48" y="48">Dispatch outcomes and measured performance</text>',
        '<text class="subtitle" x="48" y="74">Fixed-seed model results on the left; end-to-end CLI wall-clock measurements on the right</text>',
        '<text class="panel" x="48" y="116">Passenger wait and request status</text>',
        '<text class="small" x="48" y="140">Bar = p95 wait; dot = median wait. Waits use assigned requests only.</text>',
        '<rect x="48" y="154" width="14" height="14" rx="2" fill="#D97706"/><text class="label" x="68" y="166">First available</text>',
        '<rect x="190" y="154" width="14" height="14" rx="2" fill="#2563EB"/><text class="label" x="210" y="166">Nearest available</text>',
        '<circle class="median" cx="365" cy="161" r="5"/><text class="label" x="376" y="166">Median wait</text>',
    ]

    chart_x = 205
    max_bar_width = 385
    max_wait = 100
    for scenario_index, scenario in enumerate(scenarios):
        top = 202 + scenario_index * 142
        name = scenario["name"].capitalize()
        parts.append(f'<text class="panel" x="48" y="{top}">{escape(name)}</text>')
        parts.append(f'<line class="axis" x1="{chart_x}" y1="{top + 12}" x2="{chart_x + max_bar_width}" y2="{top + 12}"/>')
        for policy_index, policy in enumerate(POLICIES):
            metrics = scenario["policies"][policy]
            y = top + 27 + policy_index * 37
            p95 = metrics["p95_wait_seconds"]
            median = metrics["median_wait_seconds"]
            width = p95 / max_wait * max_bar_width
            median_x = chart_x + median / max_wait * max_bar_width
            parts.extend([
                f'<text class="label" x="48" y="{y + 17}">{POLICY_LABELS[policy]}</text>',
                f'<rect x="{chart_x}" y="{y}" width="{width:.2f}" height="24" rx="3" fill="{POLICY_COLORS[policy]}" opacity="0.88"/>',
                f'<circle class="median" cx="{median_x:.2f}" cy="{y + 12}" r="5"/>',
                f'<text class="value" x="{chart_x + max_bar_width + 12}" y="{y + 17}">median {_number(median)} s · p95 {_number(p95)} s</text>',
            ])
        metrics = scenario["policies"]["first-available"]
        status_fields = (
            "assigned_by_end_time", "completed_by_end_time",
            "assigned_but_not_completed_by_end_time", "unserved_at_end_time",
        )
        nearest_metrics = scenario["policies"]["nearest-available"]
        if any(metrics[field] != nearest_metrics[field] for field in status_fields):
            raise ValueError(f"figure requires equal request-status counts for {scenario['name']}")
        status_y = top + 108
        status = (
            f"Both: {metrics['assigned_by_end_time']} assigned · {metrics['completed_by_end_time']} completed by horizon · "
            f"{metrics['assigned_but_not_completed_by_end_time']} complete later · {metrics['unserved_at_end_time']} unserved"
        )
        parts.append(f'<text class="small" x="{chart_x}" y="{status_y}">{escape(status)}</text>')

    parts.extend([
        '<line class="divider" x1="48" y1="670" x2="1152" y2="670"/>',
        '<text class="panel" x="48" y="716">Queue optimization</text>',
        f'<text class="small" x="48" y="740">Median wall-clock runtime · {request_count:,} requests · {vehicle_count} vehicles</text>',
    ])

    benchmark_width = 490
    max_runtime_ms = 330
    for policy_index, policy in enumerate(POLICIES):
        benchmark_x = 48 + policy_index * 572
        top = 786
        key = ("large", policy)
        before_ms = before[key]["runtime_seconds"]["median"] * 1000
        after_ms = after[key]["runtime_seconds"]["median"] * 1000
        reduction = (1 - after_ms / before_ms) * 100
        before_width = before_ms / max_runtime_ms * benchmark_width
        after_width = after_ms / max_runtime_ms * benchmark_width
        parts.extend([
            f'<text class="panel" x="{benchmark_x}" y="{top}">{POLICY_LABELS[policy]}</text>',
            f'<rect x="{benchmark_x}" y="{top + 22}" width="{before_width:.2f}" height="30" rx="3" fill="#94A3B8"/>',
            f'<text class="value" x="{benchmark_x + 8}" y="{top + 42}" fill="#172033">Before · {before_ms:.1f} ms</text>',
            f'<rect x="{benchmark_x}" y="{top + 62}" width="{after_width:.2f}" height="30" rx="3" fill="#16A34A"/>',
            f'<text class="value" x="{benchmark_x + 8}" y="{top + 82}" fill="#FFFFFF">After · {after_ms:.1f} ms</text>',
            f'<text class="value" x="{benchmark_x}" y="{top + 116}">{reduction:.1f}% lower median runtime</text>',
        ])

    machine = optimized["machine"]
    build = optimized["build"]
    parts.extend([
        '<line class="divider" x1="48" y1="1000" x2="1152" y2="1000"/>',
        f'<text class="small" x="48" y="1026">{escape(machine["chip"])} · {escape(machine["memory"])} · {escape(build["compiler_version"].split(" (")[0])}</text>',
        '<text class="small" x="48" y="1048">Release build · -O3 -DNDEBUG · 1 warmup + 5 measured runs</text>',
        '<line class="divider" x1="48" y1="1080" x2="1152" y2="1080"/>',
        '<text class="small" x="48" y="1110">Model seconds are not wall-clock seconds. Assigned requests may be picked up or completed after the replay horizon.</text>',
        '<text class="small" x="48" y="1134">Sources: results/milestone2/results.json and results/milestone3/{baseline,benchmarks}.json</text>',
        '</svg>',
    ])
    return "\n".join(parts) + "\n"


def _case_map(document: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {(case["workload"], case["policy"]): case for case in document["cases"]}


def _number(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:.1f}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation", type=Path, default=Path("results/milestone2/results.json"))
    parser.add_argument("--baseline", type=Path, default=Path("results/milestone3/baseline.json"))
    parser.add_argument("--optimized", type=Path, default=Path("results/milestone3/benchmarks.json"))
    parser.add_argument("--output", type=Path, default=Path("docs/results-figure.svg"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        generate_figure(args.evaluation, args.baseline, args.optimized), encoding="utf-8"
    )
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
