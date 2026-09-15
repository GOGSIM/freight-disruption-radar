cmake_minimum_required(VERSION 3.25)

project(freight_router LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(freight_router_core
    src/graph.cpp
)

target_include_directories(freight_router_core
    PUBLIC
        ${CMAKE_CURRENT_SOURCE_DIR}/include
)

enable_testing()

add_executable(freight_router_smoke_test
    tests/smoke_test.cpp
)

target_link_libraries(freight_router_smoke_test
    PRIVATE
        freight_router_core
)

add_test(NAME freight_router_smoke_test COMMAND freight_router_smoke_test)

