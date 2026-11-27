# Milestone 3 performance results

These measurements cover deterministic synthetic workloads on one laptop. They are end-to-end CLI wall-clock times: process startup, scenario parsing, the C++ simulation, and JSON serialization are all included. Simulated `end_time`, pickup times, and completion times remain model seconds and are unrelated to wall-clock runtime.

The complete samples and metadata are in [`results/milestone3/benchmarks.json`](../results/milestone3/benchmarks.json). The pre-optimization measurements are retained in [`results/milestone3/baseline.json`](../results/milestone3/baseline.json).

## Reproduce

```sh
cmake -S . -B build-release -DCMAKE_BUILD_TYPE=Release
cmake --build build-release --parallel
ctest --test-dir build-release --output-on-failure

python3 scripts/run_benchmarks.py \
  --simulator build-release/dispatch_sim \
  --scenario-dir benchmarks/generated \
  --output results/milestone3/benchmarks.json \
  --warmups 1 \
  --repetitions 5
```

This machine needed an environment-specific libc++ include path during CMake configuration because its default Command Line Tools header directory was incomplete; that workaround is not a project requirement.

Each workload is generated locally on a 1000x1000 grid. All requests arrive at model time zero, deliberately creating a sustained FIFO backlog. The horizon is long enough to process the workload. This is a queue-heavy stress test, not a realistic demand model.

| Workload | Requests | Vehicles | Seed | Simulated end time |
|---|---:|---:|---:|---:|
| small | 1,000 | 20 | 31001 | 100,000 |
| medium | 10,000 | 50 | 31002 | 500,000 |
| large | 50,000 | 100 | 31003 | 1,500,000 |

The runner performs one untimed warmup and five measured repetitions per workload-policy pair using `time.perf_counter_ns`. Every JSON result is parsed against the milestone 1 schema. Scenario and output SHA-256 values are recorded, and each case fails if repeated outputs differ.

## Current release results

Measured 2026-11-27 on a MacBook Air (`Mac14,2`), Apple M2, 8 cores (4 performance and 4 efficiency), 24 GB RAM, macOS 15.0.1 arm64. The build used C++17, CMake `Release`, Apple Clang 16.0.0, and `-O3 -DNDEBUG`.

| Workload | Policy | Median runtime | Mean ± sample SD | CV | Median throughput |
|---|---|---:|---:|---:|---:|
| small | first-available | 8.243 ms | 8.273 ± 0.591 ms | 7.1% | 121,310 req/s |
| small | nearest-available | 8.289 ms | 8.541 ± 0.733 ms | 8.6% | 120,639 req/s |
| medium | first-available | 31.524 ms | 31.046 ± 1.373 ms | 4.4% | 317,217 req/s |
| medium | nearest-available | 29.729 ms | 29.825 ± 1.083 ms | 3.6% | 336,373 req/s |
| large | first-available | 129.599 ms | 129.871 ± 2.011 ms | 1.5% | 385,806 req/s |
| large | nearest-available | 130.134 ms | 129.697 ± 1.420 ms | 1.1% | 384,219 req/s |

## Profile and optimization

The unmodified release executable was profiled with macOS `sample` on a separate representative queue-heavy workload: 300,000 requests, 200 vehicles, seed `31999`, and scenario SHA-256 `2e9d546fe72b68c2272def8371eccdc122f0feca5761489301599b7c1c38312a`.

```sh
python3 -c 'from pathlib import Path; from benchmarks.workloads import PROFILE_WORKLOAD, write_workload; write_workload(PROFILE_WORKLOAD, Path("benchmarks/generated"))'

./build-release/dispatch_sim --scenario benchmarks/generated/profile.scenario \
  --policy nearest-available > /tmp/dispatch-profile-output.json &
sample $! 5 1 -file /tmp/dispatch-profile-baseline.txt
```

Of 4,286 sampled main-thread stacks, 4,119 (96.1%) were in `_platform_memmove` below `dispatch::simulate`. The source removed the first element of a `std::vector` waiting queue for every assignment, shifting the full remaining backlog. The measured bottleneck therefore matched the queue's linear-time front deletion.

The waiting queue was changed from `std::vector` plus `erase(begin)` to `std::deque` plus `pop_front`. No dispatch rule changed. The 300,000-request output was byte-identical before and after, with SHA-256 `7e9f3bc5fdb8fc93ae768954d04e571bc937d2b117f0ebca904ffce179f4b5be`, and all correctness tests passed.

The before/after suite used identical generated inputs, one warmup, and five measured runs:

| Workload | Policy | Before median | After median | Median runtime reduction | Runtime ratio |
|---|---|---:|---:|---:|---:|
| small | first-available | 15.495 ms | 8.243 ms | 46.8% | 1.88x |
| small | nearest-available | 10.464 ms | 8.289 ms | 20.8% | 1.26x |
| medium | first-available | 34.749 ms | 31.524 ms | 9.3% | 1.10x |
| medium | nearest-available | 34.996 ms | 29.729 ms | 15.1% | 1.18x |
| large | first-available | 303.631 ms | 129.599 ms | 57.3% | 2.34x |
| large | nearest-available | 303.260 ms | 130.134 ms | 57.1% | 2.33x |

The small cases have higher relative noise, especially the 22.5% baseline CV for small/first-available, so their apparent improvement should not be generalized. The stable large cases show the impact of removing backlog shifts for these particular burst workloads.

## Limitations

- Results apply only to this machine, compiler, build, and synthetic workload shape.
- The benchmark is end-to-end CLI throughput, not an isolated simulation-kernel microbenchmark.
- Capturing JSON through a pipe and validating it occurs outside the measured interval, but JSON generation and pipe writes inside the child process are measured.
- Burst arrivals emphasize waiting-queue behavior and do not represent the milestone 2 demand scenarios or a real city.
- Five samples characterize local variability but do not support statistical or cross-machine claims.
- CPU frequency, thermal state, and other laptop activity were not controlled.
- GPU acceleration is neither used nor relevant to this single-process CPU workload.
