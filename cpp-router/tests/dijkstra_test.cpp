#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/routing.hpp"

namespace {

freight_router::Graph make_toy_graph() {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});
    graph.add_node({3});
    graph.add_node({4});
    graph.add_edge({101, 1, 2, 10.0, 0.1F});
    graph.add_edge({102, 2, 3, 15.0, 0.2F});
    graph.add_edge({103, 1, 3, 40.0, 0.0F});
    return graph;
}

}

TEST_CASE("Dijkstra chooses the shortest toy route", "[dijkstra]") {
    const freight_router::Graph graph = make_toy_graph();
    const auto route = freight_router::dijkstra_shortest_path(graph, 1, 3);

    REQUIRE(route.status == freight_router::RouteStatus::ok);
    REQUIRE(route.nodes == std::vector<freight_router::NodeId>{1, 2, 3});
    REQUIRE(route.edges == std::vector<freight_router::EdgeId>{101, 102});
    REQUIRE(route.distance_m == 25.0);
}

TEST_CASE("Dijkstra returns an empty route for the same node", "[dijkstra]") {
    const freight_router::Graph graph = make_toy_graph();
    const auto route = freight_router::dijkstra_shortest_path(graph, 2, 2);

    REQUIRE(route.status == freight_router::RouteStatus::ok);
    REQUIRE(route.nodes == std::vector<freight_router::NodeId>{2});
    REQUIRE(route.edges.empty());
    REQUIRE(route.distance_m == 0.0);
}

TEST_CASE("Dijkstra reports an unreachable target", "[dijkstra]") {
    const freight_router::Graph graph = make_toy_graph();
    const auto route = freight_router::dijkstra_shortest_path(graph, 1, 4);

    REQUIRE(route.status == freight_router::RouteStatus::unreachable);
}

TEST_CASE("Dijkstra rejects unknown endpoints", "[dijkstra]") {
    const freight_router::Graph graph = make_toy_graph();

    REQUIRE(
        freight_router::dijkstra_shortest_path(graph, 99, 3).status
        == freight_router::RouteStatus::invalid_source
    );
    REQUIRE(
        freight_router::dijkstra_shortest_path(graph, 1, 99).status
        == freight_router::RouteStatus::invalid_target
    );
}

TEST_CASE("Dijkstra respects directed edges", "[dijkstra]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});
    graph.add_edge({101, 1, 2, 10.0, 0.0F});

    REQUIRE(
        freight_router::dijkstra_shortest_path(graph, 1, 2).status
        == freight_router::RouteStatus::ok
    );
    REQUIRE(
        freight_router::dijkstra_shortest_path(graph, 2, 1).status
        == freight_router::RouteStatus::unreachable
    );
}
