cmake_minimum_required(VERSION 3.25)

project(freight_router VERSION 0.2.0 LANGUAGES CXX)

include(CTest)

add_library(freight_router_core STATIC
    src/dijkstra.cpp
    src/graph.cpp
    src/graph_loader.cpp
)
add_library(freight_router::core ALIAS freight_router_core)

target_compile_features(freight_router_core PUBLIC cxx_std_20)
set_target_properties(freight_router_core PROPERTIES CXX_EXTENSIONS OFF)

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
        tests/graph_loader_test.cpp
        tests/graph_test.cpp
        tests/road_graph_test.cpp
        tests/smoke_test.cpp
    )

    target_link_libraries(freight_router_tests
        PRIVATE
            freight_router::core
            Catch2::Catch2WithMain
    )
    enable_router_warnings(freight_router_tests)

    include(Catch)
    catch_discover_tests(freight_router_tests)
endif()
