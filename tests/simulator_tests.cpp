#include "dispatch/simulator.hpp"

#include <cstdlib>
#include <cstdint>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>

namespace {

int failures = 0;

void check(bool condition, const std::string& message) {
    if (!condition) {
        ++failures;
        std::cerr << "FAIL: " << message << '\n';
    }
}

const dispatch::RequestResult& request(const dispatch::SimulationResult& result,
                                       const std::string& id) {
    for (const auto& item : result.requests) {
        if (item.request_id == id) return item;
    }
    throw std::logic_error("missing request " + id);
}

void assignments_and_times() {
    dispatch::Scenario scenario{10, 10, 20,
                                {{"car-a", {0, 0}}},
                                {{"ride-1", 2, {1, 1}, {4, 1}},
                                 {"ride-2", 3, {4, 2}, {4, 4}}}};
    const auto result = dispatch::simulate(scenario, dispatch::Policy::FirstAvailable);
    const auto& first = request(result, "ride-1");
    const auto& second = request(result, "ride-2");
    check(first.vehicle_id == "car-a", "first request vehicle");
    check(first.assignment_time == 2, "first assignment time");
    check(first.pickup_time == 4, "first pickup includes deadhead travel");
    check(first.completion_time == 7, "first trip completion time");
    check(second.assignment_time == 7, "waiting request assigned at completion");
    check(second.pickup_time == 8, "second pickup from prior dropoff");
    check(second.completion_time == 10, "second completion time");
}

void nearest_vehicle_and_tie_break() {
    dispatch::Scenario scenario{10, 10, 10,
                                {{"car-z", {4, 2}}, {"car-a", {2, 4}}, {"car-far", {9, 9}}},
                                {{"ride", 1, {3, 3}, {3, 4}}}};
    const auto result = dispatch::simulate(scenario, dispatch::Policy::NearestAvailable);
    const auto& ride = request(result, "ride");
    check(ride.vehicle_id == "car-a", "nearest equal-distance tie uses vehicle ID");
    check(ride.assignment_time == 1 && ride.pickup_time == 3 && ride.completion_time == 4,
          "nearest policy reports correct times");
}

void first_available_uses_longest_idle() {
    dispatch::Scenario scenario{10, 10, 10,
                                {{"car-a", {0, 0}}, {"car-b", {5, 5}}},
                                {{"first", 0, {0, 0}, {1, 0}},
                                 {"second", 2, {1, 0}, {2, 0}}}};
    const auto result = dispatch::simulate(scenario, dispatch::Policy::FirstAvailable);
    check(request(result, "first").vehicle_id == "car-a", "initial availability tie uses ID");
    check(request(result, "second").vehicle_id == "car-b",
          "first-available chooses vehicle idle since earlier time");
}

void simultaneous_events_and_request_order() {
    dispatch::Scenario scenario{10, 10, 5,
                                {{"car", {0, 0}}},
                                {{"active", 0, {0, 0}, {2, 0}},
                                 {"waiting", 1, {2, 0}, {2, 0}},
                                 {"arrival", 2, {2, 0}, {3, 0}}}};
    const auto result = dispatch::simulate(scenario, dispatch::Policy::NearestAvailable);
    check(request(result, "active").completion_time == 2, "active trip completes at simultaneous time");
    check(request(result, "waiting").assignment_time == 2,
          "completion is released and older waiting request goes first");
    check(request(result, "waiting").completion_time == 2,
          "zero-duration trip completes at assignment time");
    check(request(result, "arrival").assignment_time == 2,
          "vehicle can be reused at same timestamp after zero-duration trip");
}

void insufficient_vehicles_at_horizon() {
    dispatch::Scenario scenario{20, 20, 2,
                                {{"only-car", {0, 0}}},
                                {{"long", 0, {0, 0}, {10, 0}},
                                 {"unserved", 1, {1, 1}, {2, 2}}}};
    const auto result = dispatch::simulate(scenario, dispatch::Policy::FirstAvailable);
    check(request(result, "long").completion_time == 10,
          "trip assigned within window may complete after horizon");
    const auto& unserved = request(result, "unserved");
    check(!unserved.vehicle_id && !unserved.assignment_time && !unserved.pickup_time &&
              !unserved.completion_time,
          "queued request at horizon is represented as unserved");
}

void deterministic_request_id_order() {
    dispatch::Scenario scenario{5, 5, 1,
                                {{"car-a", {0, 0}}, {"car-b", {0, 0}}},
                                {{"ride-z", 0, {0, 0}, {1, 0}},
                                 {"ride-a", 0, {0, 0}, {1, 0}}}};
    const auto result = dispatch::simulate(scenario, dispatch::Policy::FirstAvailable);
    check(result.requests[0].request_id == "ride-a" && result.requests[0].vehicle_id == "car-a",
          "simultaneous requests sort by request ID");
    check(result.requests[1].request_id == "ride-z" && result.requests[1].vehicle_id == "car-b",
          "second simultaneous request gets second vehicle");
}

void large_manhattan_distance_does_not_wrap() {
    const auto coordinate = static_cast<std::int64_t>(std::numeric_limits<std::int32_t>::max()) - 1;
    dispatch::Scenario scenario{coordinate + 1, coordinate + 1, 0,
                                {{"car", {0, 0}}},
                                {{"large", 0, {coordinate, coordinate}, {coordinate, coordinate}}}};
    const auto result = dispatch::simulate(scenario, dispatch::Policy::FirstAvailable);
    const auto expected = coordinate * 2;
    check(request(result, "large").pickup_time == expected,
          "large Manhattan distance is calculated without 32-bit wraparound");
    check(request(result, "large").completion_time == expected,
          "large zero-length trip retains the wide pickup time");
}

void large_numeric_scenario_parses_and_runs() {
    std::istringstream input(
        "grid,2147483647,2147483647\n"
        "end_time,0\n"
        "vehicle,car,0,0\n"
        "request,large,0,2147483646,2147483646,2147483646,2147483646\n");
    const auto scenario = dispatch::parse_scenario(input);
    const auto result = dispatch::simulate(scenario, dispatch::Policy::FirstAvailable);
    check(request(result, "large").pickup_time == 4294967292LL,
          "CLI-sized large numeric fields parse and simulate without wraparound");
}

void maximum_event_time_is_representable() {
    const auto maximum = std::numeric_limits<std::int64_t>::max();
    dispatch::Scenario scenario{3, 1, maximum - 2,
                                {{"car", {0, 0}}},
                                {{"boundary", maximum - 2, {1, 0}, {2, 0}}}};
    const auto result = dispatch::simulate(scenario, dispatch::Policy::FirstAvailable);
    check(request(result, "boundary").pickup_time == maximum - 1,
          "pickup immediately below the 64-bit boundary is represented");
    check(request(result, "boundary").completion_time == maximum,
          "completion at the 64-bit boundary is represented");
}

void overflowing_event_time_is_rejected() {
    const auto maximum = std::numeric_limits<std::int64_t>::max();
    dispatch::Scenario scenario{3, 1, maximum - 2,
                                {{"car", {0, 0}}},
                                {{"overflow", maximum - 2, {2, 0}, {1, 0}}}};
    try {
        static_cast<void>(dispatch::simulate(scenario, dispatch::Policy::FirstAvailable));
        check(false, "event time outside 64-bit range must throw");
    } catch (const std::overflow_error& error) {
        check(std::string(error.what()).find("event time") != std::string::npos,
              "event time overflow has a descriptive error");
    }
}

void overflowing_manhattan_distance_is_rejected() {
    const auto maximum = std::numeric_limits<std::int64_t>::max();
    dispatch::Scenario scenario{maximum, maximum, 0,
                                {{"car", {0, 0}}},
                                {{"overflow", 0, {maximum - 1, maximum - 1},
                                  {maximum - 1, maximum - 1}}}};
    try {
        static_cast<void>(dispatch::simulate(scenario, dispatch::Policy::NearestAvailable));
        check(false, "Manhattan distance outside 64-bit range must throw");
    } catch (const std::overflow_error& error) {
        check(std::string(error.what()).find("Manhattan distance") != std::string::npos,
              "distance overflow has a descriptive error");
    }
}

void unchosen_extreme_vehicle_does_not_abort_nearest_policy() {
    const auto maximum = std::numeric_limits<std::int64_t>::max();
    dispatch::Scenario scenario{maximum, maximum, 0,
                                {{"near", {1, 0}}, {"very-far", {maximum - 1, maximum - 1}}},
                                {{"ride", 0, {0, 0}, {0, 0}}}};
    const auto result = dispatch::simulate(scenario, dispatch::Policy::NearestAvailable);
    check(request(result, "ride").vehicle_id == "near",
          "nearest policy ignores an unrepresentable distance when a nearby vehicle wins");
    check(request(result, "ride").pickup_time == 1 &&
              request(result, "ride").completion_time == 1,
          "chosen nearby trip retains representable event times");
}

}  // namespace

int main() {
    assignments_and_times();
    nearest_vehicle_and_tie_break();
    first_available_uses_longest_idle();
    simultaneous_events_and_request_order();
    insufficient_vehicles_at_horizon();
    deterministic_request_id_order();
    large_manhattan_distance_does_not_wrap();
    large_numeric_scenario_parses_and_runs();
    maximum_event_time_is_representable();
    overflowing_event_time_is_rejected();
    overflowing_manhattan_distance_is_rejected();
    unchosen_extreme_vehicle_does_not_abort_nearest_policy();
    if (failures != 0) {
        std::cerr << failures << " check(s) failed\n";
        return EXIT_FAILURE;
    }
    std::cout << "All simulator checks passed\n";
    return EXIT_SUCCESS;
}
