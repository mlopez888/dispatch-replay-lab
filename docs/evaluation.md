# Milestone 2 evaluation

The evaluation pipeline generates three deterministic scenarios from Python's local `random.Random` instance with seed `20261126`, writes the scenario files, runs the same files through both C++ policies, validates the CLI JSON, and writes machine- and human-readable results. The generated scenarios are committed so their exact inputs remain reviewable even if a future Python version changes its pseudo-random implementation.

Run it after building the simulator:

```sh
python3 scripts/run_evaluation.py \
  --simulator build/dispatch_sim \
  --scenario-dir scenarios/evaluation \
  --output-dir results/milestone2
```

Python 3.9 or newer is required; only the standard library is used. The outputs are `results/milestone2/results.json` and `results/milestone2/report.md`.

## Demand conditions

- **balanced:** six spatially spread vehicles and 30 uniformly located requests, arriving every four seconds on a 20x20 grid.
- **clustered:** five dispersed vehicles and 36 requests, with 30 pickups near `(15,15)` on a 20x20 grid.
- **overloaded:** three vehicles and 50 relatively long requests arriving every two seconds on a 25x25 grid.

These are deterministic comparison fixtures, not calibrated representations of a real city or probability samples from a population.

## Metric definitions

Metrics are calculated independently for each scenario-policy pair:

- **Passenger wait:** `pickup_time - request_time` for every request assigned by `end_time`. This includes requests whose pickup occurs after the replay horizon. Median uses the usual midpoint for an even population; p95 uses the nearest-rank method.
- **Assigned by end time:** requests with a non-null vehicle and assignment time. Milestone 1 guarantees those assignments occur no later than the inclusive `end_time`.
- **Completed by end time:** assigned requests with `completion_time <= end_time`.
- **Completes later:** requests assigned by the horizon but with `completion_time > end_time`. These are not counted as completed within the horizon.
- **Unserved at end time:** requests with no assignment when dispatch processing stops at `end_time`.
- **Vehicle utilization:** busy vehicle-seconds from assignment through completion, including travel to pickup and passenger travel, clipped to `[0, end_time]`, divided by `vehicle_count * end_time`. A fleet with capacity but no assignments has zero utilization. Zero fleet-seconds produce JSON `null`, not a misleading zero.

Wait statistics are JSON `null` when there are no assigned requests. The Markdown report renders null metrics as `n/a`.

## Regression comparison

For each scenario, the report checks both policies against one another. It emits a flag only when a policy is worse by more than one of these practical thresholds:

- median wait: 5 seconds;
- p95 wait: 10 seconds;
- unserved requests: 2 requests.

Every flag includes both policy values, their difference, and the threshold. These deterministic threshold checks are regression indicators only; they do not estimate uncertainty and must not be described as statistically significant.

## Limitations

- The three fixtures are small and share one seed; they demonstrate behavior but do not establish general policy superiority.
- Wait metrics cover assigned requests only. Always read them with unserved counts to avoid survivorship bias under overload.
- Utilization counts deadhead travel as busy and clips work after the horizon.
- A higher utilization value is not automatically better: longer deadhead routes can increase utilization while worsening service.
- The evaluation measures modeled grid seconds, not wall-clock performance. Runtime benchmarking and profiling belong to milestone 3.
