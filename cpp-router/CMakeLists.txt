cmake_minimum_required(VERSION 3.25)

project(freight_router VERSION 0.6.0 LANGUAGES CXX)

include(CTest)

add_library(freight_router_core STATIC
    src/dijkstra.cpp
    src/graph.cpp
    src/graph_loader.cpp
    src/scenario_overlay.cpp
    src/risk_field.cpp
    src/risk_diagnostics.cpp
)
add_library(freight_router::core ALIAS freight_router_core)

target_compile_features(freight_router_core PUBLIC cxx_std_20)
set_target_properties(freight_router_core PROPERTIES
    CXX_EXTENSIONS OFF
    POSITION_INDEPENDENT_CODE ON
)

target_include_directories(freight_router_core
    PUBLIC
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
)

function(enable_router_warnings target)
    if(MSVC)
        target_compile_options(${target} PRIVATE /W4 /permissive-)
    else()
        target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic)
    endif()
endfunction()

enable_router_warnings(freight_router_core)

if(BUILD_TESTING)
    find_package(Threads REQUIRED)
    find_package(Catch2 3.7.1 CONFIG QUIET)

    if(NOT Catch2_FOUND)
        include(FetchContent)

        FetchContent_Declare(
            Catch2
            GIT_REPOSITORY https://github.com/catchorg/Catch2.git
            GIT_TAG v3.7.1
            GIT_SHALLOW TRUE
        )

        FetchContent_MakeAvailable(Catch2)
    endif()

    add_executable(freight_router_tests
        tests/dijkstra_test.cpp
        tests/astar_test.cpp
        tests/graph_loader_test.cpp
        tests/graph_test.cpp
        tests/risk_field_test.cpp
        tests/risk_aware_test.cpp
        tests/road_graph_test.cpp
        tests/smoke_test.cpp
        tests/stability_test.cpp
        tests/scenario_overlay_test.cpp
        tests/source_agnostic_test.cpp
        tests/target_set_test.cpp
        tests/scenario_test.cpp
        tests/week14_oracle_test.cpp
        tests/risk_diagnostics_test.cpp
    )

    target_link_libraries(freight_router_tests
        PRIVATE
            freight_router::core
            Catch2::Catch2WithMain
            Threads::Threads
    )
    enable_router_warnings(freight_router_tests)

    include(Catch)
    catch_discover_tests(freight_router_tests)
endif()

option(FREIGHT_ROUTER_BUILD_BENCHMARKS "Build routing benchmark harness" ON)

if(FREIGHT_ROUTER_BUILD_BENCHMARKS)
    add_executable(freight_router_benchmark
        benchmarks/routing_benchmark.cpp
    )
    target_link_libraries(freight_router_benchmark PRIVATE freight_router::core)
    enable_router_warnings(freight_router_benchmark)
    if(BUILD_TESTING)
        add_test(NAME routing_benchmark_sanity COMMAND freight_router_benchmark
            --corridor 12 --branches 3 --iterations 3 --warmup 1)
        set_tests_properties(routing_benchmark_sanity PROPERTIES
            PASS_REGULAR_EXPRESSION "risk_aware" TIMEOUT 30)
        add_test(NAME routing_benchmark_rejects_zero_iterations COMMAND freight_router_benchmark
            --iterations 0)
        set_tests_properties(routing_benchmark_rejects_zero_iterations PROPERTIES WILL_FAIL TRUE TIMEOUT 30)
        add_test(NAME routing_benchmark_rejects_cost_overflow COMMAND freight_router_benchmark
            --risk-lambda 1.7976931348623157e308 --iterations 1 --warmup 0)
        set_tests_properties(routing_benchmark_rejects_cost_overflow PROPERTIES WILL_FAIL TRUE TIMEOUT 30)
    endif()
endif()

option(FREIGHT_ROUTER_BUILD_PYTHON_MODULE "Build the pybind11 Python routing module" ON)

if(FREIGHT_ROUTER_BUILD_PYTHON_MODULE)
    find_package(Python3 COMPONENTS Interpreter Development.Module REQUIRED)
    find_package(pybind11 CONFIG REQUIRED)
    find_package(Threads REQUIRED)

    pybind11_add_module(freight_router_py
        bindings/pybind_module.cpp
    )
    target_compile_definitions(freight_router_py PRIVATE
        "FREIGHT_ROUTER_BUILD_CONFIG=\"$<CONFIG>\"")

    target_link_libraries(freight_router_py
        PRIVATE
            freight_router::core
            Threads::Threads
    )
    enable_router_warnings(freight_router_py)

    if(BUILD_TESTING)
        add_test(
            NAME freight_router_py_import
            COMMAND
                ${Python3_EXECUTABLE}
                ${CMAKE_CURRENT_SOURCE_DIR}/tests/pybind_import_check.py
        )
        set_tests_properties(
            freight_router_py_import
            PROPERTIES
                ENVIRONMENT "PYTHONPATH=$<TARGET_FILE_DIR:freight_router_py>"
        )
    endif()
endif()
