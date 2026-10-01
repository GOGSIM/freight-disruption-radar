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

freight_router::Graph make_dev_mini_graph() {
    freight_router::Graph graph;
    for (freight_router::NodeId node = 1; node <= 6; ++node) {
        graph.add_node({node});
    }
    graph.add_edge({101, 1, 2, 1000.0, 0.1F});
    graph.add_edge({102, 2, 1, 1000.0, 0.1F});
    graph.add_edge({103, 2, 3, 1000.0, 0.81F});
    graph.add_edge({104, 3, 2, 1000.0, 0.81F});
    graph.add_edge({105, 3, 6, 1000.0, 0.12F});
    graph.add_edge({106, 6, 3, 1000.0, 0.12F});
    graph.add_edge({107, 1, 4, 1200.0, 0.15F});
    graph.add_edge({108, 4, 1, 1200.0, 0.15F});
    graph.add_edge({109, 4, 5, 1200.0, 0.18F});
    graph.add_edge({110, 5, 4, 1200.0, 0.18F});
    graph.add_edge({111, 5, 6, 1200.0, 0.2F});
    graph.add_edge({112, 6, 5, 1200.0, 0.2F});
    return graph;
}

}

TEST_CASE("Dijkstra chooses the shortest toy route", "[dijkstra]") {
    const freight_router::Graph graph = make_toy_graph();
    const auto route = freight_router::dijkstra_shortest_path(graph, 1, 3);

    REQUIRE(route.status == freight_router::RouteStatus::ok);
    REQUIRE(route.found());
    REQUIRE(route.nodes == std::vector<freight_router::NodeId>{1, 2, 3});
    REQUIRE(route.edges == std::vector<freight_router::EdgeId>{101, 102});
    REQUIRE(route.distance_m == 25.0);
}

TEST_CASE("Dijkstra returns an empty route for the same node", "[dijkstra]") {
    const freight_router::Graph graph = make_toy_graph();
    const auto route = freight_router::dijkstra_shortest_path(graph, 2, 2);

    REQUIRE(route.status == freight_router::RouteStatus::ok);
    REQUIRE(route.found());
    REQUIRE(route.nodes == std::vector<freight_router::NodeId>{2});
    REQUIRE(route.edges.empty());
    REQUIRE(route.distance_m == 0.0);
}

TEST_CASE("Dijkstra reports an unreachable target", "[dijkstra]") {
    const freight_router::Graph graph = make_toy_graph();
    const auto route = freight_router::dijkstra_shortest_path(graph, 1, 4);

    REQUIRE(route.status == freight_router::RouteStatus::unreachable);
    REQUIRE_FALSE(route.found());
    REQUIRE(route.nodes.empty());
    REQUIRE(route.edges.empty());
    REQUIRE_FALSE(route.distance_m.has_value());
}

TEST_CASE("Dijkstra rejects unknown endpoints", "[dijkstra]") {
    const freight_router::Graph graph = make_toy_graph();

    const auto invalid_source = freight_router::dijkstra_shortest_path(graph, 99, 3);
    const auto invalid_target = freight_router::dijkstra_shortest_path(graph, 1, 99);

    REQUIRE(invalid_source.status == freight_router::RouteStatus::invalid_source);
    REQUIRE(invalid_target.status == freight_router::RouteStatus::invalid_target);
    REQUIRE_FALSE(invalid_source.distance_m.has_value());
    REQUIRE_FALSE(invalid_target.distance_m.has_value());
}

TEST_CASE("Dijkstra respects directed edges", "[dijkstra]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});
    graph.add_edge({101, 1, 2, 10.0, 0.0F});

    REQUIRE(freight_router::dijkstra_shortest_path(graph, 1, 2).found());
    REQUIRE(
        freight_router::dijkstra_shortest_path(graph, 2, 1).status
        == freight_router::RouteStatus::unreachable
    );
}

TEST_CASE("Dijkstra tie-break is deterministic across edge insertion order", "[dijkstra]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});
    graph.add_node({3});
    graph.add_node({4});
    graph.add_edge({202, 1, 3, 10.0, 0.0F});
    graph.add_edge({204, 3, 4, 10.0, 0.0F});
    graph.add_edge({101, 1, 2, 10.0, 0.0F});
    graph.add_edge({103, 2, 4, 10.0, 0.0F});

    const auto route = freight_router::dijkstra_shortest_path(graph, 1, 4);

    REQUIRE(route.status == freight_router::RouteStatus::ok);
    REQUIRE(route.nodes == std::vector<freight_router::NodeId>{1, 2, 4});
    REQUIRE(route.edges == std::vector<freight_router::EdgeId>{101, 103});
    REQUIRE(route.distance_m == 20.0);
}

TEST_CASE("Dijkstra matches the versioned dev-mini route fixture", "[dijkstra][contract]") {
    const freight_router::Graph graph = make_dev_mini_graph();

    const auto forward = freight_router::dijkstra_shortest_path(graph, 1, 6);
    const auto reverse = freight_router::dijkstra_shortest_path(graph, 6, 1);

    REQUIRE(forward.status == freight_router::RouteStatus::ok);
    REQUIRE(forward.edges == std::vector<freight_router::EdgeId>{101, 103, 105});
    REQUIRE(forward.distance_m == 3000.0);
    REQUIRE(reverse.status == freight_router::RouteStatus::ok);
    REQUIRE(reverse.edges == std::vector<freight_router::EdgeId>{106, 104, 102});
    REQUIRE(reverse.distance_m == 3000.0);
}
