"""Parsing and metric calculation for dispatch simulator JSON output."""

from __future__ import annotations

import json
import math
import statistics
from typing import Any


POLICIES = {"first-available", "nearest-available"}
REQUEST_FIELDS = {
    "request_id",
    "vehicle_id",
    "request_time",
    "assignment_time",
    "pickup_time",
    "completion_time",
}


class OutputError(ValueError):
    """Raised when simulator output does not match the milestone 1 contract."""


def parse_simulator_output(text: str) -> dict[str, Any]:
    """Parse and validate one JSON document emitted by dispatch_sim."""
    try:
        document = json.loads(text)
    except json.JSONDecodeError as error:
        raise OutputError(f"invalid simulator JSON: {error.msg}") from error

    if not isinstance(document, dict):
        raise OutputError("simulator output must be a JSON object")
    if document.get("policy") not in POLICIES:
        raise OutputError("simulator output has an unknown policy")
    end_time = document.get("end_time")
    if not _is_nonnegative_int(end_time):
        raise OutputError("end_time must be a nonnegative integer")

    vehicles = document.get("vehicles")
    requests = document.get("requests")
    if not isinstance(vehicles, list) or not isinstance(requests, list):
        raise OutputError("vehicles and requests must be arrays")

    vehicle_ids: set[str] = set()
    for vehicle in vehicles:
        if not isinstance(vehicle, dict) or set(vehicle) != {"vehicle_id"}:
            raise OutputError("each vehicle must contain only vehicle_id")
        vehicle_id = vehicle["vehicle_id"]
        if not isinstance(vehicle_id, str) or not vehicle_id or vehicle_id in vehicle_ids:
            raise OutputError("vehicle IDs must be nonempty and unique")
        vehicle_ids.add(vehicle_id)

    request_ids: set[str] = set()
    for request in requests:
        if not isinstance(request, dict) or set(request) != REQUEST_FIELDS:
            raise OutputError("request record has unexpected fields")
        request_id = request["request_id"]
        request_time = request["request_time"]
        if not isinstance(request_id, str) or not request_id or request_id in request_ids:
            raise OutputError("request IDs must be nonempty and unique")
        if not _is_nonnegative_int(request_time) or request_time > end_time:
            raise OutputError("request_time must be within the replay horizon")
        request_ids.add(request_id)

        vehicle_id = request["vehicle_id"]
        times = [request[name] for name in ("assignment_time", "pickup_time", "completion_time")]
        if vehicle_id is None:
            if any(value is not None for value in times):
                raise OutputError("unserved requests must have null event times")
            continue
        if not isinstance(vehicle_id, str) or vehicle_id not in vehicle_ids:
            raise OutputError("served request references an unknown vehicle")
        if not all(_is_nonnegative_int(value) for value in times):
            raise OutputError("served requests must have integer event times")
        assignment_time, pickup_time, completion_time = times
        if not (request_time <= assignment_time <= end_time):
            raise OutputError("assignment_time must be within the replay horizon")
        if not assignment_time <= pickup_time <= completion_time:
            raise OutputError("request event times are out of order")
    return document


def calculate_metrics(document: dict[str, Any]) -> dict[str, Any]:
    """Calculate milestone 2 metrics from a validated simulator document."""
    end_time = document["end_time"]
    assigned = [request for request in document["requests"] if request["vehicle_id"] is not None]
    waits = sorted(request["pickup_time"] - request["request_time"] for request in assigned)
    completed = sum(request["completion_time"] <= end_time for request in assigned)

    busy_seconds = sum(
        max(0, min(request["completion_time"], end_time) - request["assignment_time"])
        for request in assigned
    )
    capacity_seconds = len(document["vehicles"]) * end_time

    return {
        "request_count": len(document["requests"]),
        "vehicle_count": len(document["vehicles"]),
        "assigned_by_end_time": len(assigned),
        "completed_by_end_time": completed,
        "assigned_but_not_completed_by_end_time": len(assigned) - completed,
        "unserved_at_end_time": len(document["requests"]) - len(assigned),
        "median_wait_seconds": statistics.median(waits) if waits else None,
        "p95_wait_seconds": _nearest_rank(waits, 0.95) if waits else None,
        "busy_vehicle_seconds_within_horizon": busy_seconds,
        "fleet_capacity_seconds_within_horizon": capacity_seconds,
        "vehicle_utilization": busy_seconds / capacity_seconds if capacity_seconds else None,
    }


def _nearest_rank(values: list[int], percentile: float) -> int:
    return values[math.ceil(percentile * len(values)) - 1]


def _is_nonnegative_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0
