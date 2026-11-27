# Dispatch Replay Lab

A small, deterministic C++17 simulator for replaying ride requests on a 2D grid and comparing dispatch policies.

This repository currently implements **milestones 1 through 3**: the simulator, command-line interface, correctness tests, reproducible fixed-seed policy evaluation, and release-mode performance benchmarks with profiling. Figures and CI belong to milestone 4 and are intentionally not included yet.

## Build and test

The only build requirements are CMake 3.16 or newer and a C++17 compiler.

```sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

Run the example with either policy:

```sh
./build/dispatch_sim --scenario examples/small.scenario --policy first-available
./build/dispatch_sim --scenario examples/small.scenario --policy nearest-available
```

Results are emitted as JSON on standard output. Diagnostics go to standard error, and invalid arguments or scenarios return a nonzero exit status.

## Scenario format

Scenarios are line-oriented CSV files. Blank lines and lines beginning with `#` are ignored. Whitespace around fields is ignored.

```text
grid,10,8
end_time,30
vehicle,v1,0,0
vehicle,v2,9,7
request,r1,0,2,1,5,1
request,r2,4,8,6,3,2
```

Each file contains exactly one `grid,width,height` record and one `end_time,seconds` record, followed by any number of:

- `vehicle,id,x,y`
- `request,id,time,pickup_x,pickup_y,dropoff_x,dropoff_y`

All numeric fields are nonnegative integers. Grid dimensions must be positive, coordinates must lie inside the zero-based grid, and request times must not exceed `end_time`. IDs must match `[A-Za-z0-9_.-]+` and be unique within their record type.

## Output interface

The CLI writes one JSON object with this shape:

```json
{
  "policy": "nearest-available",
  "end_time": 30,
  "vehicles": [
    {"vehicle_id": "v1"},
    {"vehicle_id": "v2"}
  ],
  "requests": [
    {
      "request_id": "r1",
      "vehicle_id": "v1",
      "request_time": 0,
      "assignment_time": 0,
      "pickup_time": 3,
      "completion_time": 6
    },
    {
      "request_id": "r2",
      "vehicle_id": null,
      "request_time": 4,
      "assignment_time": null,
      "pickup_time": null,
      "completion_time": null
    }
  ]
}
```

There is one request object per input request, sorted by `(request_time, request_id)`, and one vehicle object per input vehicle, sorted by ID. An unserved request has `null` for its vehicle and all three event times. This gives milestone 2 the complete fleet, assignment intervals, passenger wait (`pickup_time - request_time`), completed/unserved counts, and the data needed to define utilization over the replay horizon.

See [docs/design.md](docs/design.md) for event ordering, policy tie breaks, and model limitations.

## Fixed-seed policy evaluation

After building the simulator, generate the milestone 2 scenarios and comparison reports with:

```sh
python3 scripts/run_evaluation.py \
  --simulator build/dispatch_sim \
  --scenario-dir scenarios/evaluation \
  --output-dir results/milestone2
```

The pipeline requires Python 3.9 or newer and uses only the standard library. It runs balanced, clustered, and overloaded demand through both policies and writes:

- `results/milestone2/results.json`: complete machine-readable metrics and threshold comparisons;
- `results/milestone2/report.md`: a concise human-readable summary.

Run its tests with:

```sh
python3 -m unittest discover -s tests/python -v
```

See [docs/evaluation.md](docs/evaluation.md) for scenario assumptions, metric definitions, empty-group handling, regression thresholds, and limitations.

## Performance benchmarks

Milestone 3 adds deterministic 1,000-, 10,000-, and 50,000-request workloads, repeated end-to-end wall-clock measurements, output validation, and recorded build/machine metadata:

```sh
cmake -S . -B build-release -DCMAKE_BUILD_TYPE=Release
cmake --build build-release --parallel
python3 scripts/run_benchmarks.py --simulator build-release/dispatch_sim
```

See [docs/performance.md](docs/performance.md) for measured results, the `sample` profile, the waiting-queue optimization, reproduction details, and limitations. Benchmark-generated scenarios and release build products are intentionally untracked.

## Roadmap

1. **Complete:** deterministic C++ simulator and correctness tests.
2. **Complete:** Python evaluation of fixed-seed scenarios and operational metrics.
3. **Complete:** reproducible performance benchmarks and profiling.
4. CI, a results figure, and a polished final README.
