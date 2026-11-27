# Milestone 1 design

## Model

The simulation uses a finite, zero-based rectangular grid and whole-second time. Travel time is Manhattan distance at one grid cell per second:

```text
travel_time((x1, y1), (x2, y2)) = abs(x1 - x2) + abs(y1 - y2)
```

Vehicles start available at their declared positions at time 0. A dispatched vehicle drives to the pickup and then directly to the dropoff. Its location changes atomically to the dropoff when the trip completes; intermediate movement is not modeled.

For an assignment at time `t`:

```text
assignment_time = t
pickup_time = t + distance(vehicle_position, pickup)
completion_time = pickup_time + distance(pickup, dropoff)
```

Coordinates, scenario times, selected-trip distances, and emitted event times use signed 64-bit integers. Manhattan distance and event-time addition are checked before they are stored. Nearest-available ranks all candidate distances with a wider overflow-safe magnitude, so an unchosen far vehicle does not invalidate an otherwise representable assignment. If the chosen pickup/trip distance or pickup/completion time is greater than `INT64_MAX`, simulation stops with a nonzero exit status and a descriptive error; values are never wrapped, saturated, or emitted partially. Existing inputs within range retain the same output.

The simulator processes dispatch events only through the inclusive `end_time`. A trip assigned on or before that boundary is retained with its actual pickup and completion times, even when they are later than `end_time`. Requests still queued after the final event are unserved.

## Deterministic event loop

The next event time is the earliest request arrival or busy-vehicle completion not yet processed, provided it is at most `end_time`. At each time, the engine performs these steps in order:

1. Make every trip completing at that time available. Its vehicle is placed at that trip's dropoff and its `available_since` is the completion time.
2. Add every request arriving at that time to the waiting set.
3. Repeatedly select the oldest waiting request and dispatch it while both a waiting request and an available vehicle exist.

Waiting requests are ordered by `(request_time, request_id)`. This means arrivals at the same time are independent of their order in the scenario file.

An assignment whose pickup and dropoff distances are both zero completes immediately. The engine makes that vehicle available again at the same timestamp and continues step 3, so zero-duration work cannot strand requests or require advancing the clock.

## Policies and tie breaks

Both policies choose a vehicle only after the next waiting request has been selected.

- `first-available` chooses the vehicle with the smallest `(available_since, vehicle_id)`. Initial vehicles have `available_since = 0`.
- `nearest-available` chooses the vehicle with the smallest `(Manhattan distance to pickup, vehicle_id)`.

String IDs use ordinary bytewise lexicographic ordering. These complete ordering rules make results repeatable across runs and independent of input record order.

## Input validation

A scenario must contain exactly one positive `grid,width,height` record and exactly one nonnegative `end_time,seconds` record. Numeric fields must fit a signed 64-bit integer. Coordinates must be inside the grid. Request times must be between zero and `end_time`, inclusive. Vehicle IDs and request IDs are separately unique and match `[A-Za-z0-9_.-]+`. Unknown records, missing fields, extra fields, malformed integers, and required arithmetic outside the signed 64-bit range are errors.

The CLI accepts:

```text
dispatch_sim --scenario FILE --policy first-available|nearest-available
```

It prints JSON results to standard output. Parse and usage errors are printed to standard error and return a nonzero status.

## Output schema

The top-level JSON object contains:

- `policy`: the selected CLI policy name.
- `end_time`: the scenario's inclusive dispatch boundary.
- `vehicles`: every input vehicle as `{"vehicle_id": string}`, sorted by vehicle ID. Including idle vehicles allows later evaluation to use the full fleet size.
- `requests`: every input request, sorted by `(request_time, request_id)`.

Each request contains `request_id`, `vehicle_id`, `request_time`, `assignment_time`, `pickup_time`, and `completion_time`. A served request has a string vehicle ID and integer event times. An unserved request has JSON `null` for the vehicle ID and all assignment-related times; its request time remains an integer.

Milestone 2 can compute passenger wait as `pickup_time - request_time`, count served and unserved records, and derive per-vehicle busy intervals from assignment and completion times. Any utilization definition must state whether time beyond `end_time` is counted or clipped.

## Limitations

- The grid has no roads, obstacles, traffic, capacity, cancellations, or shared rides.
- All positions and times are integers; speed is fixed and identical for every vehicle.
- Vehicles do not reposition unless assigned, and requests never expire before `end_time`.
- The model tracks only a vehicle's last completed dropoff, not its position while busy.
- `end_time` bounds new dispatch decisions, not trip execution. Consequently, completion times may exceed it.
- Policies are intentionally greedy and have no future knowledge.
