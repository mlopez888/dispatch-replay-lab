# Dispatch Replay Lab

[![CI](https://github.com/mlopez888/dispatch-replay-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/mlopez888/dispatch-replay-lab/actions/workflows/ci.yml)

A deterministic C++17 ride-dispatch simulator with reproducible policy evaluation and performance analysis. It replays timestamped requests on a 2D grid, compares first-available and nearest-available dispatch, emits machine-readable JSON, and keeps simulated service metrics separate from wall-clock engine performance.

![Dispatch policy outcomes and measured performance](docs/results-figure.svg)

## What the results show

- On the fixed-seed balanced scenario, nearest-available reduced median passenger wait from **20.0 s to 12.5 s** and p95 wait from **35 s to 24 s**. Both policies left **2 requests unserved**, so the wait comparison uses equal assigned populations.
- Under overload, both policies left **40 of 50 requests unserved**. Their reported waits—median 51 s / p95 90 s for first-available and median 50 s / p95 92 s for nearest-available—cover only the 10 assigned requests and must be read with the unserved count.
- Profiling found repeated front deletion from the waiting vector in 96.1% of sampled main-thread stacks. Replacing it with a deque preserved byte-identical output. On the synthetic 50,000-request, 100-vehicle burst workload, median end-to-end runtime changed from **303.6 ms to 129.6 ms** for first-available and **303.3 ms to 130.1 ms** for nearest-available.

Performance measurements used a CMake Release build (`-O3 -DNDEBUG`), Apple Clang 16, and five measured runs after one warmup on an Apple M2 MacBook Air with 24 GB RAM. They include process startup, parsing, simulation, and JSON serialization; they are not cross-machine claims. See [the performance report](docs/performance.md) for samples, variability, seeds, and limitations.

## Build and test

Requirements: CMake 3.16+, a C++17 compiler, and Python 3.9+ using only the standard library.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
python3 -m unittest discover -s tests/python -v
```

CI runs the same C++ and Python test suites on a clean Ubuntu runner. It does not enforce machine-dependent speed thresholds.

## Replay a scenario

```sh
./build/dispatch_sim \
  --scenario examples/small.scenario \
  --policy nearest-available
```

Use `first-available` for the other policy. The CLI prints deterministic JSON containing every request and vehicle ID plus request, assignment, pickup, and completion times. Invalid input is reported on standard error with a nonzero exit status.

The line-oriented scenario format is intentionally small:

```text
grid,10,8
end_time,30
vehicle,v1,0,0
vehicle,v2,9,7
request,r1,0,2,1,5,1
request,r2,4,8,6,3,2
```

Travel time is Manhattan distance at one grid cell per simulated second. Full ordering and tie rules are in [the simulator design](docs/design.md).

Coordinates and times use checked signed 64-bit arithmetic. If a required Manhattan distance or event time exceeds that range, the CLI fails with a descriptive error instead of wrapping or emitting partial results.

## Understand request status

These states are deliberately distinct:

1. A request **arrives** at `request_time`.
2. It is **assigned** to a vehicle at `assignment_time`, always no later than the inclusive `end_time`.
3. The vehicle reaches the passenger at `pickup_time`; passenger wait is `pickup_time - request_time`.
4. The trip **completes** at `completion_time`.

Pickup and completion may occur after `end_time` for work assigned by the horizon. “Completed by horizon” means `completion_time <= end_time`; “completes later” means an assignment exists but completion is later. An **unserved** request has no assignment by the horizon and uses JSON `null` for vehicle, assignment, pickup, and completion.

Wait statistics cover assigned requests only. Always interpret them alongside assigned and unserved counts, especially under overload. [Evaluation definitions](docs/evaluation.md) document median, nearest-rank p95, completion, and utilization precisely.

## Reproduce policy evaluation

```sh
python3 scripts/run_evaluation.py \
  --simulator build/dispatch_sim \
  --scenario-dir results/local/evaluation-scenarios \
  --output-dir results/local/evaluation
```

This regenerates balanced, clustered, and overloaded scenarios from seed `20261126`, runs identical inputs through both policies, validates the JSON, and writes `results.json` plus `report.md` under the chosen output directory. The committed reference report is [results/milestone2/report.md](results/milestone2/report.md).

## Reproduce performance benchmarks

```sh
cmake -S . -B build-release -DCMAKE_BUILD_TYPE=Release
cmake --build build-release --parallel

python3 scripts/run_benchmarks.py \
  --simulator build-release/dispatch_sim \
  --scenario-dir benchmarks/generated \
  --output results/local/benchmarks.json \
  --warmups 1 \
  --repetitions 5
```

The benchmark runner generates fixed-seed 1,000-, 10,000-, and 50,000-request workloads, measures actual wall-clock runtime with `time.perf_counter_ns`, reports throughput and sample variability, validates every CLI result, and rejects nondeterministic output. No benchmark threshold runs in CI.

Regenerate the README figure from committed results with:

```sh
python3 scripts/generate_results_figure.py
```

## Replay a release regression

Compare a known baseline executable with a candidate on identical scenarios and both policies:

```sh
python3 scripts/replay_regression.py \
  --baseline path/to/baseline/dispatch_sim \
  --candidate build/dispatch_sim \
  --scenario scenarios/evaluation/balanced.scenario \
  --scenario scenarios/evaluation/clustered.scenario \
  --scenario scenarios/evaluation/overloaded.scenario \
  --output-dir results/local/regression-replay
```

The report lists every per-request arrival, vehicle, assignment, pickup, and completion difference even when aggregate changes remain below the documented thresholds. It verifies the reported horizon, request IDs and arrivals, and fleet IDs against each scenario; records executable SHA-256 hashes; and compares the existing wait, assignment, completion, unserved, and utilization metrics. Thresholds are validated CLI options whose documented current values remain the defaults and appear in each reproduction command. See [release regression replay](docs/regression-replay.md), the [clean self-comparison](results/regression/example/report.md), and the clearly labeled [changed-fixture example](results/regression/changed-fixture/report.md). This checks deterministic behavior only; runtime benchmarks remain separate.

## Correctness coverage

The C++ checks cover:

- exact assignment, pickup, and completion times, including travel to pickup;
- both dispatch policies and deterministic vehicle-ID tie breaks;
- simultaneous arrivals and completions;
- FIFO request ordering independent of input order;
- zero-duration trips reused at the same timestamp;
- assignments that complete after the horizon and requests left unserved;
- large-coordinate Manhattan arithmetic, the exact 64-bit event-time boundary, and rejected overflow.

Python checks independently cover JSON schema validation, median and nearest-rank p95 calculations, empty groups, utilization clipping, deterministic workload generation, benchmark variability summaries, figure reproducibility, and identical/changed release replay fixtures.

## Repository map

```text
include/dispatch/       C++ data model and simulator interface
src/                    event loop, scenario parser, JSON CLI
tests/                  C++ and Python correctness tests
evaluation/             milestone 2 metrics and fixed-seed scenarios
benchmarks/             milestone 3 workload definitions
scripts/                evaluation, benchmark, and figure entry points
results/                committed machine-readable measurements and reports
docs/                   design, evaluation, and performance methodology
.github/workflows/      portable C++/Python CI
```

## Limitations

- The grid has no road network, traffic, cancellations, capacity constraints, pooling, or vehicle repositioning.
- All times and coordinates are integers; every vehicle travels at the same fixed speed.
- Numeric fields and derived distances/event times are limited to the signed 64-bit range; out-of-range scenarios are rejected.
- Dispatch policies are greedy and have no future knowledge.
- The three service scenarios and one benchmark machine do not establish general policy superiority or production capacity.
- Assigned-only wait metrics can hide unmet demand, which is why unserved counts are always reported.
- Performance workloads use burst arrivals that emphasize queue behavior; wall-clock results include CLI parsing and serialization.
- Laptop thermal state and background activity were not controlled. No statistical-significance or cross-machine claim is made.
