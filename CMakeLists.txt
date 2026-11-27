cmake_minimum_required(VERSION 3.16)

project(dispatch_replay_lab VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(dispatch_core
    src/scenario.cpp
    src/simulator.cpp
)
target_include_directories(dispatch_core PUBLIC include)
target_compile_options(dispatch_core PRIVATE -Wall -Wextra -Wpedantic)

add_executable(dispatch_sim src/main.cpp)
target_link_libraries(dispatch_sim PRIVATE dispatch_core)
target_compile_options(dispatch_sim PRIVATE -Wall -Wextra -Wpedantic)

include(CTest)
if(BUILD_TESTING)
    add_executable(dispatch_tests tests/simulator_tests.cpp)
    target_link_libraries(dispatch_tests PRIVATE dispatch_core)
    target_compile_options(dispatch_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME dispatch_tests COMMAND dispatch_tests)
endif()
