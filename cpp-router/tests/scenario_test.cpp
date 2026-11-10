#include <unordered_map>
#include <unordered_set>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/routing.hpp"

TEST_CASE("request-scoped blocked edges change route without mutating graph", "[scenario]") {
    freight_router::Graph graph;
    for (freight_router::NodeId id = 1; id <= 4; ++id) graph.add_node({id});
    graph.add_edge({11, 1, 2, 10.0, 0.1F});
    graph.add_edge({12, 2, 4, 10.0, 0.1F});
    graph.add_edge({13, 1, 3, 15.0, 0.2F});
    graph.add_edge({14, 3, 4, 15.0, 0.2F});
    const auto baseline = freight_router::dijkstra_shortest_path(graph, 1, 4);
    const freight_router::RiskField block_shortcut{{}, {11}};
    const freight_router::RiskField block_every_exit{{}, {11, 13}};
    const auto scenario = freight_router::dijkstra_shortest_path(graph, 1, 4, block_shortcut);
    const auto unreachable = freight_router::dijkstra_shortest_path(graph, 1, 4, block_every_exit);
    const auto after = freight_router::dijkstra_shortest_path(graph, 1, 4);
    REQUIRE(baseline.edges == std::vector<freight_router::EdgeId>{11, 12});
    REQUIRE(scenario.edges == std::vector<freight_router::EdgeId>{13, 14});
    REQUIRE(unreachable.status == freight_router::RouteStatus::unreachable);
    REQUIRE(after.edges == baseline.edges);
}

TEST_CASE("blocked edge wins over risk override", "[scenario]") {
    freight_router::Graph graph;
    for (freight_router::NodeId id = 1; id <= 3; ++id) graph.add_node({id});
    graph.add_edge({11, 1, 2, 10.0, 0.1F});
    graph.add_edge({12, 1, 3, 20.0, 0.2F});
    graph.add_edge({13, 3, 2, 20.0, 0.2F});
    const freight_router::RiskField field{{{11, 0.0F}}, {11}};
    const auto route = freight_router::risk_aware_path(graph, 1, 2, field, 3.0);
    REQUIRE(route.edges == std::vector<freight_router::EdgeId>{12, 13});
}
