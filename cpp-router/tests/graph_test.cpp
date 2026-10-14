#include <limits>
#include <stdexcept>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/graph.hpp"

TEST_CASE("Graph stores directed outgoing edges", "[graph]") {
    freight_router::Graph graph;
    graph.reserve(2, 1);
    graph.add_node({1});
    graph.add_node({2});
    graph.add_edge({101, 1, 2, 125.0, 0.25F});

    REQUIRE(graph.node_count() == 2);
    REQUIRE(graph.edge_count() == 1);
    REQUIRE(graph.outgoing_edges(1).front().id == 101);
    REQUIRE(graph.outgoing_edges(2).empty());
}

TEST_CASE("Graph reserve keeps the graph contract unchanged", "[graph][road-graph]") {
    freight_router::Graph graph;
    graph.reserve(3, 2);
    graph.add_node({8'000'000'001});
    graph.add_node({8'000'000'002});
    graph.add_node({8'000'000'003});
    graph.add_edge({9'000'000'002, 8'000'000'002, 8'000'000'003, 125.0, 0.0F});
    graph.add_edge({9'000'000'001, 8'000'000'001, 8'000'000'002, 100.0, 0.0F});

    REQUIRE(graph.node_count() == 3);
    REQUIRE(graph.edge_count() == 2);
    REQUIRE(graph.outgoing_edges(8'000'000'001).front().id == 9'000'000'001);
}

TEST_CASE("Graph stores outgoing edges in deterministic EdgeId order", "[graph]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});
    graph.add_node({3});
    graph.add_edge({103, 1, 3, 125.0, 0.25F});
    graph.add_edge({101, 1, 2, 100.0, 0.1F});

    REQUIRE(graph.outgoing_edges(1).at(0).id == 101);
    REQUIRE(graph.outgoing_edges(1).at(1).id == 103);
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
    REQUIRE_THROWS_AS(
        graph.add_edge({102, 2, 1, 125.0, 0.25F}),
        std::invalid_argument
    );
}

TEST_CASE("Graph rejects duplicate node ids", "[graph][validation]") {
    freight_router::Graph graph;
    graph.add_node({1});

    REQUIRE_THROWS_AS(graph.add_node({1}), std::invalid_argument);
}

TEST_CASE("Graph rejects duplicate edge ids", "[graph][validation]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});
    graph.add_edge({101, 1, 2, 125.0, 0.25F});

    REQUIRE_THROWS_AS(
        graph.add_edge({101, 1, 2, 150.0, 0.5F}),
        std::invalid_argument
    );
}

TEST_CASE("Graph rejects invalid edge distances", "[graph][validation]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});

    const double distances[] = {
        0.0,
        -1.0,
        std::numeric_limits<double>::infinity(),
        std::numeric_limits<double>::quiet_NaN(),
    };

    for (const double distance : distances) {
        REQUIRE_THROWS_AS(
            graph.add_edge({101, 1, 2, distance, 0.25F}),
            std::invalid_argument
        );
    }
}

TEST_CASE("Graph rejects invalid edge risks", "[graph][validation]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});

    const float risks[] = {
        -0.01F,
        1.01F,
        std::numeric_limits<float>::infinity(),
        std::numeric_limits<float>::quiet_NaN(),
    };

    for (const float risk : risks) {
        REQUIRE_THROWS_AS(
            graph.add_edge({101, 1, 2, 125.0, risk}),
            std::invalid_argument
        );
    }
}
