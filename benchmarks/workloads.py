"""Generate deterministic synthetic benchmark scenarios."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
import random


@dataclass(frozen=True)
class Workload:
    name: str
    request_count: int
    vehicle_count: int
    seed: int
    grid_size: int
    end_time: int


WORKLOADS = (
    Workload("small", 1_000, 20, 31001, 1_000, 100_000),
    Workload("medium", 10_000, 50, 31002, 1_000, 500_000),
    Workload("large", 50_000, 100, 31003, 1_000, 1_500_000),
)

PROFILE_WORKLOAD = Workload("profile", 300_000, 200, 31999, 1_000, 3_000_000)


def write_workload(workload: Workload, directory: Path) -> tuple[Path, str]:
    """Write one fixed-seed burst workload and return its path and SHA-256."""
    rng = random.Random(workload.seed)
    lines = [
        f"# Benchmark workload {workload.name}; seed {workload.seed}",
        f"grid,{workload.grid_size},{workload.grid_size}",
        f"end_time,{workload.end_time}",
        "",
    ]
    id_width = len(str(workload.request_count))
    for index in range(workload.vehicle_count):
        lines.append(
            f"vehicle,vehicle-{index + 1:04d},{rng.randrange(workload.grid_size)},"
            f"{rng.randrange(workload.grid_size)}"
        )
    lines.append("")
    for index in range(workload.request_count):
        lines.append(
            f"request,request-{index + 1:0{id_width}d},0,"
            f"{rng.randrange(workload.grid_size)},{rng.randrange(workload.grid_size)},"
            f"{rng.randrange(workload.grid_size)},{rng.randrange(workload.grid_size)}"
        )
    content = "\n".join(lines) + "\n"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{workload.name}.scenario"
    path.write_text(content, encoding="utf-8")
    return path, hashlib.sha256(content.encode()).hexdigest()
