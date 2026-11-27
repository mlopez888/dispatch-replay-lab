#include "dispatch/simulator.hpp"

#include <algorithm>
#include <cstdint>
#include <deque>
#include <limits>
#include <sstream>
#include <stdexcept>

namespace dispatch {
namespace {

std::uint64_t absolute_difference(std::int64_t left, std::int64_t right) {
    if (left >= right) {
        return static_cast<std::uint64_t>(left) - static_cast<std::uint64_t>(right);
    }
    return static_cast<std::uint64_t>(right) - static_cast<std::uint64_t>(left);
}

struct DistanceMagnitude {
    bool carry{};
    std::uint64_t low{};
};

bool operator<(DistanceMagnitude left, DistanceMagnitude right) {
    if (left.carry != right.carry) return !left.carry;
    return left.low < right.low;
}

bool operator==(DistanceMagnitude left, DistanceMagnitude right) {
    return left.carry == right.carry && left.low == right.low;
}

DistanceMagnitude distance_magnitude(Point left, Point right) {
    const auto x_distance = absolute_difference(left.x, right.x);
    const auto y_distance = absolute_difference(left.y, right.y);
    const auto low = x_distance + y_distance;
    return {low < x_distance, low};
}

std::int64_t distance(Point left, Point right) {
    const auto magnitude = distance_magnitude(left, right);
    const auto maximum = static_cast<std::uint64_t>(std::numeric_limits<std::int64_t>::max());
    if (magnitude.carry || magnitude.low > maximum) {
        throw std::overflow_error("Manhattan distance exceeds the supported 64-bit range");
    }
    return static_cast<std::int64_t>(magnitude.low);
}

std::int64_t add_time(std::int64_t time, std::int64_t travel_time) {
    if (time < 0 || travel_time < 0 ||
        travel_time > std::numeric_limits<std::int64_t>::max() - time) {
        throw std::overflow_error("event time exceeds the supported 64-bit range");
    }
    return time + travel_time;
}

struct VehicleState {
    std::string id;
    Point location;
    std::int64_t available_since{};
    bool available{true};
    std::int64_t completion_time{};
    Point destination;
};

std::string json_string(const std::string& value) {
    std::ostringstream output;
    output << '"';
    for (const unsigned char ch : value) {
        switch (ch) {
            case '"': output << "\\\""; break;
            case '\\': output << "\\\\"; break;
            case '\b': output << "\\b"; break;
            case '\f': output << "\\f"; break;
            case '\n': output << "\\n"; break;
            case '\r': output << "\\r"; break;
            case '\t': output << "\\t"; break;
            default: output << static_cast<char>(ch); break;
        }
    }
    output << '"';
    return output.str();
}

template <typename T>
void optional_json(std::ostringstream& output, const std::optional<T>& value) {
    if (value) output << *value;
    else output << "null";
}

void optional_json(std::ostringstream& output, const std::optional<std::string>& value) {
    if (value) output << json_string(*value);
    else output << "null";
}

}  // namespace

Policy parse_policy(const std::string& value) {
    if (value == "first-available") return Policy::FirstAvailable;
    if (value == "nearest-available") return Policy::NearestAvailable;
    throw std::runtime_error("unknown policy '" + value +
                             "' (expected first-available or nearest-available)");
}

std::string policy_name(Policy policy) {
    return policy == Policy::FirstAvailable ? "first-available" : "nearest-available";
}

SimulationResult simulate(const Scenario& scenario, Policy policy) {
    std::vector<VehicleState> vehicles;
    vehicles.reserve(scenario.vehicles.size());
    for (const auto& vehicle : scenario.vehicles) {
        vehicles.push_back({vehicle.id, vehicle.start, 0, true, 0, vehicle.start});
    }
    std::sort(vehicles.begin(), vehicles.end(), [](const auto& left, const auto& right) {
        return left.id < right.id;
    });

    std::vector<const Request*> ordered_requests;
    ordered_requests.reserve(scenario.requests.size());
    for (const auto& request : scenario.requests) ordered_requests.push_back(&request);
    std::sort(ordered_requests.begin(), ordered_requests.end(), [](const auto* left, const auto* right) {
        if (left->request_time != right->request_time) return left->request_time < right->request_time;
        return left->id < right->id;
    });

    SimulationResult result{policy, scenario.end_time, {}, {}};
    for (const auto& vehicle : vehicles) result.vehicle_ids.push_back(vehicle.id);
    for (const auto* request : ordered_requests) {
        result.requests.push_back({request->id, request->request_time, std::nullopt,
                                   std::nullopt, std::nullopt, std::nullopt});
    }

    std::deque<std::size_t> waiting;
    std::size_t next_request = 0;
    std::int64_t now = 0;
    while (now <= scenario.end_time) {
        for (auto& vehicle : vehicles) {
            if (!vehicle.available && vehicle.completion_time <= now) {
                vehicle.available = true;
                vehicle.available_since = vehicle.completion_time;
                vehicle.location = vehicle.destination;
            }
        }
        while (next_request < ordered_requests.size() &&
               ordered_requests[next_request]->request_time <= now) {
            waiting.push_back(next_request++);
        }

        while (!waiting.empty()) {
            const std::size_t request_index = waiting.front();
            const Request& request = *ordered_requests[request_index];
            auto chosen = vehicles.end();
            for (auto it = vehicles.begin(); it != vehicles.end(); ++it) {
                if (!it->available) continue;
                if (chosen == vehicles.end()) {
                    chosen = it;
                    continue;
                }
                if (policy == Policy::FirstAvailable) {
                    if (it->available_since < chosen->available_since ||
                        (it->available_since == chosen->available_since && it->id < chosen->id)) {
                        chosen = it;
                    }
                } else {
                    const auto candidate_distance = distance_magnitude(it->location, request.pickup);
                    const auto chosen_distance = distance_magnitude(chosen->location, request.pickup);
                    if (candidate_distance < chosen_distance ||
                        (candidate_distance == chosen_distance && it->id < chosen->id)) {
                        chosen = it;
                    }
                }
            }
            if (chosen == vehicles.end()) break;

            const std::int64_t pickup_time = add_time(now, distance(chosen->location, request.pickup));
            const std::int64_t completion_time =
                add_time(pickup_time, distance(request.pickup, request.dropoff));
            auto& request_result = result.requests[request_index];
            request_result.vehicle_id = chosen->id;
            request_result.assignment_time = now;
            request_result.pickup_time = pickup_time;
            request_result.completion_time = completion_time;
            chosen->available = false;
            chosen->completion_time = completion_time;
            chosen->destination = request.dropoff;
            waiting.pop_front();

            if (completion_time == now) {
                chosen->available = true;
                chosen->available_since = now;
                chosen->location = chosen->destination;
            }
        }

        std::optional<std::int64_t> next_time;
        if (next_request < ordered_requests.size()) {
            next_time = ordered_requests[next_request]->request_time;
        }
        for (const auto& vehicle : vehicles) {
            if (!vehicle.available && (!next_time || vehicle.completion_time < *next_time)) {
                next_time = vehicle.completion_time;
            }
        }
        if (!next_time || *next_time > scenario.end_time) break;
        if (*next_time <= now) {
            throw std::logic_error("simulation did not advance");
        }
        now = *next_time;
    }
    return result;
}

std::string to_json(const SimulationResult& result) {
    std::ostringstream output;
    output << "{\n  \"policy\": " << json_string(policy_name(result.policy))
           << ",\n  \"end_time\": " << result.end_time << ",\n  \"vehicles\": [";
    for (std::size_t index = 0; index < result.vehicle_ids.size(); ++index) {
        if (index != 0) output << ',';
        output << "\n    {\"vehicle_id\": " << json_string(result.vehicle_ids[index]) << '}';
    }
    if (!result.vehicle_ids.empty()) output << '\n';
    output << "  ],\n  \"requests\": [";
    for (std::size_t index = 0; index < result.requests.size(); ++index) {
        const auto& request = result.requests[index];
        if (index != 0) output << ',';
        output << "\n    {\"request_id\": " << json_string(request.request_id)
               << ", \"vehicle_id\": ";
        optional_json(output, request.vehicle_id);
        output << ", \"request_time\": " << request.request_time << ", \"assignment_time\": ";
        optional_json(output, request.assignment_time);
        output << ", \"pickup_time\": ";
        optional_json(output, request.pickup_time);
        output << ", \"completion_time\": ";
        optional_json(output, request.completion_time);
        output << '}';
    }
    if (!result.requests.empty()) output << '\n';
    output << "  ]\n}\n";
    return output.str();
}

}  // namespace dispatch
