#pragma once

#include "dispatch/scenario.hpp"

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace dispatch {

enum class Policy { FirstAvailable, NearestAvailable };

struct RequestResult {
    std::string request_id;
    std::int64_t request_time{};
    std::optional<std::string> vehicle_id;
    std::optional<std::int64_t> assignment_time;
    std::optional<std::int64_t> pickup_time;
    std::optional<std::int64_t> completion_time;
};

struct SimulationResult {
    Policy policy;
    std::int64_t end_time{};
    std::vector<std::string> vehicle_ids;
    std::vector<RequestResult> requests;
};

Policy parse_policy(const std::string& value);
std::string policy_name(Policy policy);
SimulationResult simulate(const Scenario& scenario, Policy policy);
std::string to_json(const SimulationResult& result);

}  // namespace dispatch
