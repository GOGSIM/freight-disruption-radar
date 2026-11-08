#include <algorithm>
#include <array>
#include <limits>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/routing.hpp"

TEST_CASE("endpoint target sets agree with an exhaustive single-target oracle", "[endpoints]") {
    freight_router::Graph graph;
    for (const auto id : {-1, 0, 1, 2, 3}) {
        graph.add_node({id, 51.0, 5.0 + id * .01, true});
    }
    graph.add_edge({10, -1, 0, 2, .8F});
    graph.add_edge({11, -1, 1, 3, .1F});
    graph.add_edge({12, 0, 2, 5, .2F});
    graph.add_edge({13, 1, 2, 1, .3F});
    for (unsigned mask = 1; mask < 32; ++mask) {
        std::vector<freight_router::NodeId> targets;
        double oracle = std::numeric_limits<double>::infinity();
        for (int bit = 0; bit < 5; ++bit) {
            if (mask & (1U << bit)) {
                targets.push_back(bit - 1);
                const auto single = freight_router::dijkstra_shortest_path(graph, -1, bit - 1);
                if (single.found()) oracle = std::min(oracle, single.distance_m.value());
            }
        }
        const auto result = freight_router::dijkstra_shortest_path_to_any(graph, -1, targets);
        const auto astar = freight_router::astar_shortest_path_to_any(graph, -1, targets);
        REQUIRE(result.status == astar.status);
        REQUIRE(result.distance_m == astar.distance_m);
        if (oracle == std::numeric_limits<double>::infinity()) {
            REQUIRE(result.status == freight_router::RouteStatus::unreachable);
        } else {
            REQUIRE(result.distance_m == oracle);
            REQUIRE(std::find(targets.begin(), targets.end(), result.nodes.back()) != targets.end());
        }
    }
    const std::array<freight_router::NodeId, 2> targets{0, 1};
    REQUIRE(freight_router::risk_aware_path_to_any(graph, -1, targets, {}, 10).nodes.back() == 1);
    REQUIRE(freight_router::dijkstra_shortest_path_to_any(graph, -1, targets).nodes.back() == 0);
    REQUIRE(freight_router::dijkstra_shortest_path_to_any(graph, -1, {}).status
        == freight_router::RouteStatus::invalid_target);
    const std::array<freight_router::NodeId, 2> bad{-1, 99};
    REQUIRE(freight_router::astar_shortest_path_to_any(graph, -1, bad).status
        == freight_router::RouteStatus::invalid_target);
}
