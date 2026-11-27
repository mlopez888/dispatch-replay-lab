#include "dispatch/scenario.hpp"
#include "dispatch/simulator.hpp"

#include <exception>
#include <iostream>
#include <string>

namespace {

void usage(std::ostream& output) {
    output << "Usage: dispatch_sim --scenario FILE --policy first-available|nearest-available\n";
}

}  // namespace

int main(int argc, char* argv[]) {
    std::string scenario_path;
    std::string policy_value;
    for (int index = 1; index < argc; ++index) {
        const std::string argument = argv[index];
        if (argument == "--help" || argument == "-h") {
            usage(std::cout);
            return 0;
        }
        if ((argument == "--scenario" || argument == "--policy") && index + 1 < argc) {
            const std::string value = argv[++index];
            if (argument == "--scenario") scenario_path = value;
            else policy_value = value;
            continue;
        }
        std::cerr << "error: unknown or incomplete argument '" << argument << "'\n";
        usage(std::cerr);
        return 2;
    }
    if (scenario_path.empty() || policy_value.empty()) {
        std::cerr << "error: --scenario and --policy are required\n";
        usage(std::cerr);
        return 2;
    }

    try {
        const auto scenario = dispatch::load_scenario(scenario_path);
        const auto result = dispatch::simulate(scenario, dispatch::parse_policy(policy_value));
        std::cout << dispatch::to_json(result);
    } catch (const std::exception& error) {
        std::cerr << "error: " << error.what() << '\n';
        return 1;
    }
    return 0;
}
