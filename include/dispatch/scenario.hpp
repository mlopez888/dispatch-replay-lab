#pragma once

#include <istream>
#include <string>
#include <vector>

namespace dispatch {

struct Point {
    int x{};
    int y{};
};

struct Vehicle {
    std::string id;
    Point start;
};

struct Request {
    std::string id;
    int request_time{};
    Point pickup;
    Point dropoff;
};

struct Scenario {
    int width{};
    int height{};
    int end_time{};
    std::vector<Vehicle> vehicles;
    std::vector<Request> requests;
};

Scenario parse_scenario(std::istream& input);
Scenario load_scenario(const std::string& path);

}  // namespace dispatch
