#pragma once

#include <istream>
#include <cstdint>
#include <string>
#include <vector>

namespace dispatch {

struct Point {
    std::int64_t x{};
    std::int64_t y{};
};

struct Vehicle {
    std::string id;
    Point start;
};

struct Request {
    std::string id;
    std::int64_t request_time{};
    Point pickup;
    Point dropoff;
};

struct Scenario {
    std::int64_t width{};
    std::int64_t height{};
    std::int64_t end_time{};
    std::vector<Vehicle> vehicles;
    std::vector<Request> requests;
};

Scenario parse_scenario(std::istream& input);
Scenario load_scenario(const std::string& path);

}  // namespace dispatch
