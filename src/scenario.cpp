#include "dispatch/scenario.hpp"

#include <algorithm>
#include <cctype>
#include <charconv>
#include <fstream>
#include <set>
#include <sstream>
#include <stdexcept>

namespace dispatch {
namespace {

std::string trim(std::string value) {
    const auto not_space = [](unsigned char ch) { return !std::isspace(ch); };
    value.erase(value.begin(), std::find_if(value.begin(), value.end(), not_space));
    value.erase(std::find_if(value.rbegin(), value.rend(), not_space).base(), value.end());
    return value;
}

std::vector<std::string> split_csv(const std::string& line) {
    std::vector<std::string> fields;
    std::stringstream stream(line);
    std::string field;
    while (std::getline(stream, field, ',')) {
        fields.push_back(trim(field));
    }
    if (!line.empty() && line.back() == ',') {
        fields.emplace_back();
    }
    return fields;
}

std::int64_t integer(const std::string& text, int line_number, const char* name) {
    std::int64_t value{};
    const char* begin = text.data();
    const char* end = begin + text.size();
    const auto parsed = std::from_chars(begin, end, value);
    if (text.empty() || parsed.ec != std::errc{} || parsed.ptr != end) {
        throw std::runtime_error("line " + std::to_string(line_number) + ": invalid " + name + " '" + text + "'");
    }
    return value;
}

void require_fields(const std::vector<std::string>& fields, std::size_t count, int line_number) {
    if (fields.size() != count) {
        throw std::runtime_error("line " + std::to_string(line_number) + ": expected " +
                                 std::to_string(count) + " fields, got " +
                                 std::to_string(fields.size()));
    }
}

bool valid_id(const std::string& id) {
    return !id.empty() && std::all_of(id.begin(), id.end(), [](unsigned char ch) {
        return std::isalnum(ch) || ch == '_' || ch == '.' || ch == '-';
    });
}

void check_point(Point point, const Scenario& scenario, const std::string& context) {
    if (point.x < 0 || point.y < 0 || point.x >= scenario.width || point.y >= scenario.height) {
        throw std::runtime_error(context + " is outside the grid");
    }
}

}  // namespace

Scenario parse_scenario(std::istream& input) {
    Scenario scenario;
    bool saw_grid = false;
    bool saw_end_time = false;
    std::set<std::string> vehicle_ids;
    std::set<std::string> request_ids;
    std::string line;
    int line_number = 0;

    while (std::getline(input, line)) {
        ++line_number;
        line = trim(line);
        if (line.empty() || line.front() == '#') {
            continue;
        }
        const auto fields = split_csv(line);
        const auto& type = fields.front();
        if (type == "grid") {
            require_fields(fields, 3, line_number);
            if (saw_grid) throw std::runtime_error("line " + std::to_string(line_number) + ": duplicate grid");
            scenario.width = integer(fields[1], line_number, "grid width");
            scenario.height = integer(fields[2], line_number, "grid height");
            saw_grid = true;
        } else if (type == "end_time") {
            require_fields(fields, 2, line_number);
            if (saw_end_time) throw std::runtime_error("line " + std::to_string(line_number) + ": duplicate end_time");
            scenario.end_time = integer(fields[1], line_number, "end time");
            saw_end_time = true;
        } else if (type == "vehicle") {
            require_fields(fields, 4, line_number);
            if (!valid_id(fields[1])) throw std::runtime_error("line " + std::to_string(line_number) + ": invalid vehicle ID");
            if (!vehicle_ids.insert(fields[1]).second) throw std::runtime_error("line " + std::to_string(line_number) + ": duplicate vehicle ID");
            scenario.vehicles.push_back({fields[1], {integer(fields[2], line_number, "x"), integer(fields[3], line_number, "y")}});
        } else if (type == "request") {
            require_fields(fields, 7, line_number);
            if (!valid_id(fields[1])) throw std::runtime_error("line " + std::to_string(line_number) + ": invalid request ID");
            if (!request_ids.insert(fields[1]).second) throw std::runtime_error("line " + std::to_string(line_number) + ": duplicate request ID");
            scenario.requests.push_back({fields[1], integer(fields[2], line_number, "request time"),
                                         {integer(fields[3], line_number, "pickup x"), integer(fields[4], line_number, "pickup y")},
                                         {integer(fields[5], line_number, "dropoff x"), integer(fields[6], line_number, "dropoff y")}});
        } else {
            throw std::runtime_error("line " + std::to_string(line_number) + ": unknown record type '" + type + "'");
        }
    }

    if (!saw_grid || scenario.width <= 0 || scenario.height <= 0) {
        throw std::runtime_error("scenario requires one grid record with positive dimensions");
    }
    if (!saw_end_time || scenario.end_time < 0) {
        throw std::runtime_error("scenario requires one nonnegative end_time record");
    }
    for (const auto& vehicle : scenario.vehicles) {
        check_point(vehicle.start, scenario, "vehicle " + vehicle.id + " start");
    }
    for (const auto& request : scenario.requests) {
        if (request.request_time < 0 || request.request_time > scenario.end_time) {
            throw std::runtime_error("request " + request.id + " time is outside the replay window");
        }
        check_point(request.pickup, scenario, "request " + request.id + " pickup");
        check_point(request.dropoff, scenario, "request " + request.id + " dropoff");
    }
    return scenario;
}

Scenario load_scenario(const std::string& path) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("cannot open scenario: " + path);
    return parse_scenario(input);
}

}  // namespace dispatch
