#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/routing.hpp"

namespace {

freight_router::Graph make_geographic_graph() {
    freight_router::Graph graph;
    graph.add_node({1, 29.75, -95.40, true});
    graph.add_node({2, 29.75, -95.38, true});
    graph.add_node({3, 29.75, -95.36, true});
    graph.add_node({4, 29.77, -95.38, true});
    graph.add_node({5, 29.75, -95.34, true});
    graph.add_edge({101, 1, 2, 1000.0, 0.1F});
    graph.add_edge({102, 2, 3, 1000.0, 0.2F});
    graph.add_edge({103, 3, 5, 1000.0, 0.3F});
    graph.add_edge({104, 1, 4, 1200.0, 0.1F});
    graph.add_edge({105, 4, 5, 2400.0, 0.1F});
    return graph;
}

}

TEST_CASE("A-star and Dijkstra return the same optimum", "[astar][correctness]") {
    const auto graph = make_geographic_graph();
    const auto dijkstra = freight_router::dijkstra_shortest_path(graph, 1, 5);
    const auto astar = freight_router::astar_shortest_path(graph, 1, 5);

    REQUIRE(astar.status == freight_router::RouteStatus::ok);
    REQUIRE(astar.distance_m == dijkstra.distance_m);
    REQUIRE(astar.edges == dijkstra.edges);
    REQUIRE(astar.weighted_risk == dijkstra.weighted_risk);
    REQUIRE(astar.max_edge_risk == dijkstra.max_edge_risk);
    REQUIRE(astar.expanded_nodes <= dijkstra.expanded_nodes);
}

TEST_CASE("A-star preserves endpoint and unreachable statuses", "[astar][correctness]") {
    auto graph = make_geographic_graph();
    graph.add_node({99, 30.0, -96.0, true});

    REQUIRE(freight_router::astar_shortest_path(graph, 1, 1).found());
    REQUIRE(
        freight_router::astar_shortest_path(graph, 1, 99).status
        == freight_router::RouteStatus::unreachable
    );
    REQUIRE(
        freight_router::astar_shortest_path(graph, -1, 5).status
        == freight_router::RouteStatus::invalid_source
    );
}

TEST_CASE("scaled Haversine remains admissible for synthetic distances", "[astar][heuristic]") {
    freight_router::Graph graph;
    graph.add_node({1, 0.0, 0.0, true});
    graph.add_node({2, 0.0, 1.0, true});
    graph.add_node({3, 0.0, 2.0, true});
    graph.add_edge({101, 1, 2, 1.0, 0.0F});
    graph.add_edge({102, 2, 3, 1.0, 0.0F});
    graph.add_edge({103, 1, 3, 3.0, 0.0F});

    const auto astar = freight_router::astar_shortest_path(graph, 1, 3);
    REQUIRE(astar.edges == std::vector<freight_router::EdgeId>{101, 102});
    REQUIRE(astar.distance_m == 2.0);
}
