import json
import unittest

from evaluation.metrics import OutputError, calculate_metrics, parse_simulator_output


def result_document(*, end_time=10, vehicles=None, requests=None, policy="first-available"):
    return {
        "policy": policy,
        "end_time": end_time,
        "vehicles": vehicles if vehicles is not None else [{"vehicle_id": "v1"}],
        "requests": requests if requests is not None else [],
    }


class MetricTests(unittest.TestCase):
    def test_metrics_distinguish_assigned_completed_and_unserved(self):
        document = result_document(
            vehicles=[{"vehicle_id": "v1"}, {"vehicle_id": "v2"}],
            requests=[
                {
                    "request_id": "r1", "vehicle_id": "v1", "request_time": 0,
                    "assignment_time": 0, "pickup_time": 2, "completion_time": 8,
                },
                {
                    "request_id": "r2", "vehicle_id": "v2", "request_time": 4,
                    "assignment_time": 8, "pickup_time": 12, "completion_time": 15,
                },
                {
                    "request_id": "r3", "vehicle_id": None, "request_time": 5,
                    "assignment_time": None, "pickup_time": None, "completion_time": None,
                },
            ],
        )
        metrics = calculate_metrics(document)
        self.assertEqual(metrics["assigned_by_end_time"], 2)
        self.assertEqual(metrics["completed_by_end_time"], 1)
        self.assertEqual(metrics["assigned_but_not_completed_by_end_time"], 1)
        self.assertEqual(metrics["unserved_at_end_time"], 1)
        self.assertEqual(metrics["median_wait_seconds"], 5)
        self.assertEqual(metrics["p95_wait_seconds"], 8)
        self.assertEqual(metrics["busy_vehicle_seconds_within_horizon"], 10)
        self.assertEqual(metrics["fleet_capacity_seconds_within_horizon"], 20)
        self.assertEqual(metrics["vehicle_utilization"], 0.5)

    def test_empty_request_group_reports_null_waits_and_zero_utilization(self):
        metrics = calculate_metrics(result_document())
        self.assertIsNone(metrics["median_wait_seconds"])
        self.assertIsNone(metrics["p95_wait_seconds"])
        self.assertEqual(metrics["vehicle_utilization"], 0)
        self.assertEqual(metrics["assigned_by_end_time"], 0)

    def test_no_fleet_seconds_reports_null_utilization(self):
        metrics = calculate_metrics(result_document(end_time=0, vehicles=[]))
        self.assertIsNone(metrics["vehicle_utilization"])
        self.assertEqual(metrics["fleet_capacity_seconds_within_horizon"], 0)


class ParsingTests(unittest.TestCase):
    def test_parses_independently_specified_valid_output(self):
        text = json.dumps(result_document(
            policy="nearest-available",
            requests=[{
                "request_id": "request-a", "vehicle_id": "v1", "request_time": 1,
                "assignment_time": 3, "pickup_time": 5, "completion_time": 9,
            }],
        ))
        parsed = parse_simulator_output(text)
        self.assertEqual(parsed["requests"][0]["pickup_time"], 5)
        self.assertEqual(parsed["policy"], "nearest-available")

    def test_rejects_non_json_text(self):
        with self.assertRaisesRegex(OutputError, "invalid simulator JSON"):
            parse_simulator_output("not json")

    def test_rejects_partial_null_unserved_record(self):
        document = result_document(requests=[{
            "request_id": "r1", "vehicle_id": None, "request_time": 1,
            "assignment_time": 2, "pickup_time": None, "completion_time": None,
        }])
        with self.assertRaisesRegex(OutputError, "null event times"):
            parse_simulator_output(json.dumps(document))

    def test_rejects_unknown_vehicle_and_out_of_order_times(self):
        unknown_vehicle = result_document(requests=[{
            "request_id": "r1", "vehicle_id": "missing", "request_time": 1,
            "assignment_time": 2, "pickup_time": 3, "completion_time": 4,
        }])
        with self.assertRaisesRegex(OutputError, "unknown vehicle"):
            parse_simulator_output(json.dumps(unknown_vehicle))

        out_of_order = result_document(requests=[{
            "request_id": "r1", "vehicle_id": "v1", "request_time": 1,
            "assignment_time": 4, "pickup_time": 3, "completion_time": 5,
        }])
        with self.assertRaisesRegex(OutputError, "out of order"):
            parse_simulator_output(json.dumps(out_of_order))


if __name__ == "__main__":
    unittest.main()
