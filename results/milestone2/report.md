# Milestone 2 policy comparison

Fixed evaluation seed: `20261126`. Values are deterministic model outputs, not statistical significance claims.

| Scenario | Policy | Median wait (s) | p95 wait (s) | Assigned | Completed by horizon | Completes later | Unserved | Utilization |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| balanced | first-available | 20 | 35 | 28 | 22 | 6 | 2 | 91.2% |
| balanced | nearest-available | 12.5 | 24 | 28 | 22 | 6 | 2 | 84.3% |
| clustered | first-available | 6 | 23 | 36 | 31 | 5 | 0 | 72.0% |
| clustered | nearest-available | 4 | 23 | 36 | 31 | 5 | 0 | 68.4% |
| overloaded | first-available | 51 | 90 | 10 | 7 | 3 | 40 | 98.0% |
| overloaded | nearest-available | 50 | 92 | 10 | 7 | 3 | 40 | 98.0% |

## Scenario assumptions

- **balanced:** Six vehicles, 30 uniformly located requests, and one arrival every four seconds.
- **clustered:** Five dispersed vehicles and 36 arrivals; 30 pickups are within two cells of (15,15).
- **overloaded:** Three vehicles, 50 arrivals every two seconds, and deliberately long grid trips.

## Regression threshold checks

- **balanced:** `first-available` median wait was 20 versus 12.5 for `nearest-available` (difference 7.5; flag when difference > 5).
- **balanced:** `first-available` p95 wait was 35 versus 24 for `nearest-available` (difference 11; flag when difference > 10).

Thresholds are differences greater than 5 seconds for median wait, 10 seconds for p95 wait, or 2 requests for unserved demand. They are practical regression indicators only.

Wait statistics include every request assigned by `end_time`, even if pickup or completion is later. Completion counts include only `completion_time <= end_time`. Utilization includes deadhead and passenger time, clips each assigned busy interval to the replay horizon, and divides by total fleet-seconds.
