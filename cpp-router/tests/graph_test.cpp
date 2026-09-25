#include <stdexcept>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/graph.hpp"

TEST_CASE("Graph stores directed outgoing edges", "[graph]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});
    graph.add_edge({101, 1, 2, 125.0, 0.25F});

    REQUIRE(graph.node_count() == 2);
    REQUIRE(graph.edge_count() == 1);
    REQUIRE(graph.outgoing_edges(1).front().id == 101);
    REQUIRE(graph.outgoing_edges(2).empty());
}

TEST_CASE("Graph rejects non-positive edge distance", "[graph][validation]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});

    REQUIRE_THROWS_AS(
        graph.add_edge({101, 1, 2, 0.0, 0.25F}),
        std::invalid_argument
    );
}

TEST_CASE("Graph rejects missing endpoints", "[graph][validation]") {
    freight_router::Graph graph;
    graph.add_node({1});

    REQUIRE_THROWS_AS(
        graph.add_edge({101, 1, 2, 125.0, 0.25F}),
        std::invalid_argument
    );
}
