# Release regression replay

Baseline: `build/dispatch_sim`  
Candidate: `build/dispatch_sim`

Cases: 6 · behavioral differences: 0 requests in 0 cases · metric flags: 0 in 0 cases

Metric flags use strict thresholds: median wait increase > 5 s, p95 wait increase > 10 s, assigned or completed decrease > 2 requests, completes-later or unserved increase > 2 requests, or absolute utilization change > 0.05. A null/non-null change is always flagged. Behavioral differences are always reported and do not use thresholds.

## scenarios/evaluation/balanced.scenario — first-available

Request behavior: identical.

### Service metrics

| Metric | Baseline | Candidate | Candidate − baseline | Flag |
|---|---:|---:|---:|---|
| median_wait_seconds | 20 | 20 | 0 | no |
| p95_wait_seconds | 35 | 35 | 0 | no |
| assigned_by_end_time | 28 | 28 | 0 | no |
| completed_by_end_time | 22 | 22 | 0 | no |
| assigned_but_not_completed_by_end_time | 6 | 6 | 0 | no |
| unserved_at_end_time | 2 | 2 | 0 | no |
| vehicle_utilization | 0.9125 | 0.9125 | 0 | no |
| busy_vehicle_seconds_within_horizon | 657 | 657 | 0 | no |
| fleet_capacity_seconds_within_horizon | 720 | 720 | 0 | no |
| request_count | 30 | 30 | 0 | no |
| vehicle_count | 6 | 6 | 0 | no |

Reproduce:

```sh
python3 scripts/replay_regression.py --baseline build/dispatch_sim --candidate build/dispatch_sim --scenario scenarios/evaluation/balanced.scenario --policy first-available --output-dir results/local/regression-replay
```

## scenarios/evaluation/balanced.scenario — nearest-available

Request behavior: identical.

### Service metrics

| Metric | Baseline | Candidate | Candidate − baseline | Flag |
|---|---:|---:|---:|---|
| median_wait_seconds | 12.5 | 12.5 | 0 | no |
| p95_wait_seconds | 24 | 24 | 0 | no |
| assigned_by_end_time | 28 | 28 | 0 | no |
| completed_by_end_time | 22 | 22 | 0 | no |
| assigned_but_not_completed_by_end_time | 6 | 6 | 0 | no |
| unserved_at_end_time | 2 | 2 | 0 | no |
| vehicle_utilization | 0.843056 | 0.843056 | 0 | no |
| busy_vehicle_seconds_within_horizon | 607 | 607 | 0 | no |
| fleet_capacity_seconds_within_horizon | 720 | 720 | 0 | no |
| request_count | 30 | 30 | 0 | no |
| vehicle_count | 6 | 6 | 0 | no |

Reproduce:

```sh
python3 scripts/replay_regression.py --baseline build/dispatch_sim --candidate build/dispatch_sim --scenario scenarios/evaluation/balanced.scenario --policy nearest-available --output-dir results/local/regression-replay
```

## scenarios/evaluation/clustered.scenario — first-available

Request behavior: identical.

### Service metrics

| Metric | Baseline | Candidate | Candidate − baseline | Flag |
|---|---:|---:|---:|---|
| median_wait_seconds | 6 | 6 | 0 | no |
| p95_wait_seconds | 23 | 23 | 0 | no |
| assigned_by_end_time | 36 | 36 | 0 | no |
| completed_by_end_time | 31 | 31 | 0 | no |
| assigned_but_not_completed_by_end_time | 5 | 5 | 0 | no |
| unserved_at_end_time | 0 | 0 | 0 | no |
| vehicle_utilization | 0.72 | 0.72 | 0 | no |
| busy_vehicle_seconds_within_horizon | 396 | 396 | 0 | no |
| fleet_capacity_seconds_within_horizon | 550 | 550 | 0 | no |
| request_count | 36 | 36 | 0 | no |
| vehicle_count | 5 | 5 | 0 | no |

Reproduce:

```sh
python3 scripts/replay_regression.py --baseline build/dispatch_sim --candidate build/dispatch_sim --scenario scenarios/evaluation/clustered.scenario --policy first-available --output-dir results/local/regression-replay
```

## scenarios/evaluation/clustered.scenario — nearest-available

Request behavior: identical.

### Service metrics

| Metric | Baseline | Candidate | Candidate − baseline | Flag |
|---|---:|---:|---:|---|
| median_wait_seconds | 4 | 4 | 0 | no |
| p95_wait_seconds | 23 | 23 | 0 | no |
| assigned_by_end_time | 36 | 36 | 0 | no |
| completed_by_end_time | 31 | 31 | 0 | no |
| assigned_but_not_completed_by_end_time | 5 | 5 | 0 | no |
| unserved_at_end_time | 0 | 0 | 0 | no |
| vehicle_utilization | 0.683636 | 0.683636 | 0 | no |
| busy_vehicle_seconds_within_horizon | 376 | 376 | 0 | no |
| fleet_capacity_seconds_within_horizon | 550 | 550 | 0 | no |
| request_count | 36 | 36 | 0 | no |
| vehicle_count | 5 | 5 | 0 | no |

Reproduce:

```sh
python3 scripts/replay_regression.py --baseline build/dispatch_sim --candidate build/dispatch_sim --scenario scenarios/evaluation/clustered.scenario --policy nearest-available --output-dir results/local/regression-replay
```

## scenarios/evaluation/overloaded.scenario — first-available

Request behavior: identical.

### Service metrics

| Metric | Baseline | Candidate | Candidate − baseline | Flag |
|---|---:|---:|---:|---|
| median_wait_seconds | 51 | 51 | 0 | no |
| p95_wait_seconds | 90 | 90 | 0 | no |
| assigned_by_end_time | 10 | 10 | 0 | no |
| completed_by_end_time | 7 | 7 | 0 | no |
| assigned_but_not_completed_by_end_time | 3 | 3 | 0 | no |
| unserved_at_end_time | 40 | 40 | 0 | no |
| vehicle_utilization | 0.98 | 0.98 | 0 | no |
| busy_vehicle_seconds_within_horizon | 294 | 294 | 0 | no |
| fleet_capacity_seconds_within_horizon | 300 | 300 | 0 | no |
| request_count | 50 | 50 | 0 | no |
| vehicle_count | 3 | 3 | 0 | no |

Reproduce:

```sh
python3 scripts/replay_regression.py --baseline build/dispatch_sim --candidate build/dispatch_sim --scenario scenarios/evaluation/overloaded.scenario --policy first-available --output-dir results/local/regression-replay
```

## scenarios/evaluation/overloaded.scenario — nearest-available

Request behavior: identical.

### Service metrics

| Metric | Baseline | Candidate | Candidate − baseline | Flag |
|---|---:|---:|---:|---|
| median_wait_seconds | 50 | 50 | 0 | no |
| p95_wait_seconds | 92 | 92 | 0 | no |
| assigned_by_end_time | 10 | 10 | 0 | no |
| completed_by_end_time | 7 | 7 | 0 | no |
| assigned_but_not_completed_by_end_time | 3 | 3 | 0 | no |
| unserved_at_end_time | 40 | 40 | 0 | no |
| vehicle_utilization | 0.98 | 0.98 | 0 | no |
| busy_vehicle_seconds_within_horizon | 294 | 294 | 0 | no |
| fleet_capacity_seconds_within_horizon | 300 | 300 | 0 | no |
| request_count | 50 | 50 | 0 | no |
| vehicle_count | 3 | 3 | 0 | no |

Reproduce:

```sh
python3 scripts/replay_regression.py --baseline build/dispatch_sim --candidate build/dispatch_sim --scenario scenarios/evaluation/overloaded.scenario --policy nearest-available --output-dir results/local/regression-replay
```
