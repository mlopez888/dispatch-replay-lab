# Release regression replay

- Baseline: `tests/fixtures/regression/baseline_simulator.py`
- Baseline executable SHA-256: `9411411259082e3ec3f46bec5a47e438c7e0aa6171f0857eab9cf1b366ba4270`
- Candidate: `tests/fixtures/regression/candidate_simulator.py`
- Candidate executable SHA-256: `42418de8743d4810554a853bbe445eaf26915081c8d737b5d34651744b36c877`

Cases: 1 · request behavior differences: 1 across 1 cases · metric flags: 1 in 1 cases · input contract differences: 0 in 0 cases

## Effective metric thresholds

| Threshold | Value |
|---|---:|
| median_wait_seconds_increase | 5 |
| p95_wait_seconds_increase | 10 |
| assigned_by_end_time_decrease | 2 |
| completed_by_end_time_decrease | 2 |
| assigned_but_not_completed_by_end_time_increase | 2 |
| unserved_at_end_time_increase | 2 |
| vehicle_utilization_absolute_change | 0.05 |

Metric comparisons use strict thresholds (equality does not flag). A null/non-null change is always flagged. Exact request behavior and scenario input contract differences are always reported and do not use thresholds.

## tests/fixtures/regression/changed.scenario — first-available

Scenario input contract: identical to supplied scenario.

### Request behavior differences

| Request | Field | Baseline | Candidate |
|---|---|---:|---:|
| request-1 | pickup_time | 1 | 8 |

### Service metrics

| Metric | Baseline | Candidate | Candidate − baseline | Flag |
|---|---:|---:|---:|---|
| median_wait_seconds | 1 | 8 | 7 | yes |
| p95_wait_seconds | 1 | 8 | 7 | no |
| assigned_by_end_time | 1 | 1 | 0 | no |
| completed_by_end_time | 1 | 1 | 0 | no |
| assigned_but_not_completed_by_end_time | 0 | 0 | 0 | no |
| unserved_at_end_time | 0 | 0 | 0 | no |
| vehicle_utilization | 0.9 | 0.9 | 0 | no |
| busy_vehicle_seconds_within_horizon | 9 | 9 | 0 | no |
| fleet_capacity_seconds_within_horizon | 10 | 10 | 0 | no |
| request_count | 1 | 1 | 0 | no |
| vehicle_count | 1 | 1 | 0 | no |

Reproduce:

```sh
python3 scripts/replay_regression.py --baseline tests/fixtures/regression/baseline_simulator.py --candidate tests/fixtures/regression/candidate_simulator.py --scenario tests/fixtures/regression/changed.scenario --policy first-available --output-dir results/local/regression-replay --median-wait-increase 5 --p95-wait-increase 10 --assigned-decrease 2 --completed-decrease 2 --completes-later-increase 2 --unserved-increase 2 --utilization-change 0.05
```
