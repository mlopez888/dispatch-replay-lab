#!/usr/bin/env python3
"""Known-good test fixture for demonstrating release regression detection."""

import json
import sys


policy = sys.argv[sys.argv.index("--policy") + 1]
print(json.dumps({
    "policy": policy,
    "end_time": 10,
    "vehicles": [{"vehicle_id": "vehicle-1"}],
    "requests": [{
        "request_id": "request-1",
        "vehicle_id": "vehicle-1",
        "request_time": 0,
        "assignment_time": 0,
        "pickup_time": 1,
        "completion_time": 9,
    }],
}, sort_keys=True))
