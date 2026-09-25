cmake_minimum_required(VERSION 3.25)

project(freight_router LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

include(CTest)

add_library(freight_router_core
    src/dijkstra.cpp
    src/graph.cpp
)

target_include_directories(freight_router_core
    PUBLIC
        ${CMAKE_CURRENT_SOURCE_DIR}/include
)

if(BUILD_TESTING)
    include(FetchContent)

    FetchContent_Declare(
        Catch2
        GIT_REPOSITORY https://github.com/catchorg/Catch2.git
        GIT_TAG v3.7.1
        GIT_SHALLOW TRUE
    )

    FetchContent_MakeAvailable(Catch2)

    add_executable(freight_router_smoke_test
        tests/dijkstra_test.cpp
        tests/graph_test.cpp
        tests/smoke_test.cpp
    )

    target_link_libraries(freight_router_smoke_test
        PRIVATE
            freight_router_core
            Catch2::Catch2WithMain
    )

    include(Catch)
    catch_discover_tests(freight_router_smoke_test)
endif()
