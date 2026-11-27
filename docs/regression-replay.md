# Release regression replay

The replay tool compares a baseline simulator executable and a candidate simulator executable on identical scenario files and policies. It validates both JSON documents, compares request-level behavior, recalculates the milestone 2 service metrics, and writes deterministic JSON and Markdown reports.

```sh
python3 scripts/replay_regression.py \
  --baseline path/to/baseline/dispatch_sim \
  --candidate build/dispatch_sim \
  --scenario scenarios/evaluation/balanced.scenario \
  --scenario scenarios/evaluation/clustered.scenario \
  --scenario scenarios/evaluation/overloaded.scenario \
  --output-dir results/local/regression-replay
```

Both policies run by default; use `--policy first-available` or `--policy nearest-available` to select one. The output directory contains `results.json` and `report.md`. Each case includes a copyable command scoped to that scenario and policy.

The process exits zero only when there are no request-level differences and no metric flags. An executable or schema failure is an error rather than a comparison result.

## Exact behavior contract

For every request ID, the tool compares:

- assigned vehicle ID, including served versus unserved;
- assignment time;
- pickup time;
- completion time;
- request presence if one executable omits or adds a request record.

Every exact difference is reported. Request behavior does not have a tolerance, so a one-second change appears even when aggregate metrics stay below every threshold.

## Service metric comparison

The tool uses `evaluation.metrics.calculate_metrics`, preserving the milestone 2 definitions for median and nearest-rank p95 wait, assigned/completed/completes-later/unserved counts, and utilization clipped to the replay horizon. It also reports busy and fleet-capacity seconds plus request and vehicle counts.

Metric flags use strict, directional thresholds. Equality with a threshold does not flag.

| Metric change in candidate | Flag when |
|---|---:|
| Median wait increase | > 5 seconds |
| p95 wait increase | > 10 seconds |
| Assigned count decrease | > 2 requests |
| Completed-by-horizon decrease | > 2 requests |
| Completes-later count increase | > 2 requests |
| Unserved count increase | > 2 requests |
| Utilization change in either direction | > 0.05 absolute |
| Null/non-null metric transition | Always |

Utilization is flagged as a change rather than labeled good or bad because higher utilization can reflect productive service or longer deadhead travel. Threshold flags are deterministic release-review rules, not statistical-significance claims.

## Limitations

- Baseline and candidate must implement the milestone 1 CLI and JSON schema.
- Comparison is sequential and intentionally measures behavior, not runtime. Performance benchmarking remains in `scripts/run_benchmarks.py`.
- Thresholds are project review tolerances, not evidence that smaller aggregate differences are harmless; exact request differences remain visible.
- The tool compares only scenarios supplied on the command line and cannot prove equivalence for unseen inputs.
- Scenario files and executable paths are recorded as provided, so use stable repository-relative paths for byte-for-byte reproducible reports.
