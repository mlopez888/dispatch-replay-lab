"""Deterministic fixed-seed evaluation scenario generation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import random


EVALUATION_SEED = 20261126


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    assumptions: str
    width: int
    height: int
    end_time: int
    vehicles: tuple[tuple[str, int, int], ...]
    requests: tuple[tuple[str, int, int, int, int, int], ...]

    def render(self) -> str:
        lines = [
            f"# Generated with evaluation seed {EVALUATION_SEED}: {self.name}",
            f"grid,{self.width},{self.height}",
            f"end_time,{self.end_time}",
            "",
        ]
        lines.extend(f"vehicle,{vehicle_id},{x},{y}" for vehicle_id, x, y in self.vehicles)
        lines.append("")
        lines.extend(
            f"request,{request_id},{time},{px},{py},{dx},{dy}"
            for request_id, time, px, py, dx, dy in self.requests
        )
        return "\n".join(lines) + "\n"


def build_scenarios(seed: int = EVALUATION_SEED) -> tuple[Scenario, ...]:
    return (
        _balanced(random.Random(seed + 1)),
        _clustered(random.Random(seed + 2)),
        _overloaded(random.Random(seed + 3)),
    )


def write_scenarios(directory: Path, seed: int = EVALUATION_SEED) -> tuple[Scenario, ...]:
    scenarios = build_scenarios(seed)
    directory.mkdir(parents=True, exist_ok=True)
    for scenario in scenarios:
        (directory / f"{scenario.name}.scenario").write_text(scenario.render(), encoding="utf-8")
    return scenarios


def _balanced(rng: random.Random) -> Scenario:
    vehicles = (
        ("vehicle-01", 2, 2), ("vehicle-02", 2, 17), ("vehicle-03", 10, 5),
        ("vehicle-04", 10, 14), ("vehicle-05", 17, 2), ("vehicle-06", 17, 17),
    )
    requests = []
    for index in range(30):
        requests.append((
            f"request-{index + 1:03d}", index * 4, rng.randrange(20), rng.randrange(20),
            rng.randrange(20), rng.randrange(20),
        ))
    return Scenario(
        "balanced", "Evenly spread fleet with steady, spatially uniform demand.",
        "Six vehicles, 30 uniformly located requests, and one arrival every four seconds.",
        20, 20, 120, vehicles, tuple(requests),
    )


def _clustered(rng: random.Random) -> Scenario:
    vehicles = (
        ("vehicle-01", 1, 1), ("vehicle-02", 1, 18), ("vehicle-03", 10, 10),
        ("vehicle-04", 18, 1), ("vehicle-05", 18, 18),
    )
    requests = []
    for index in range(36):
        if index < 30:
            px = _clamp(15 + rng.randint(-2, 2), 0, 19)
            py = _clamp(15 + rng.randint(-2, 2), 0, 19)
            dx = _clamp(15 + rng.randint(-4, 4), 0, 19)
            dy = _clamp(15 + rng.randint(-4, 4), 0, 19)
        else:
            px, py, dx, dy = (rng.randrange(20) for _ in range(4))
        requests.append((f"request-{index + 1:03d}", index * 3, px, py, dx, dy))
    return Scenario(
        "clustered", "Demand is concentrated in the northeast while the fleet starts dispersed.",
        "Five dispersed vehicles and 36 arrivals; 30 pickups are within two cells of (15,15).",
        20, 20, 110, vehicles, tuple(requests),
    )


def _overloaded(rng: random.Random) -> Scenario:
    vehicles = (("vehicle-01", 2, 2), ("vehicle-02", 12, 12), ("vehicle-03", 22, 22))
    requests = []
    for index in range(50):
        px, py = rng.randrange(25), rng.randrange(25)
        dx = (px + rng.randint(6, 15)) % 25
        dy = (py + rng.randint(6, 15)) % 25
        requests.append((f"request-{index + 1:03d}", index * 2, px, py, dx, dy))
    return Scenario(
        "overloaded", "Arrival pressure and long trips exceed the small fleet's capacity.",
        "Three vehicles, 50 arrivals every two seconds, and deliberately long grid trips.",
        25, 25, 100, vehicles, tuple(requests),
    )


def _clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(value, maximum))
