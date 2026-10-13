#include <unordered_map>
#include <stdexcept>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "freight_router/routing.hpp"

TEST_CASE("route metrics use the active risk field", "[routing][risk-field][contract]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});
    graph.add_node({3});
    graph.add_edge({101, 1, 2, 100.0, 0.1F});
    graph.add_edge({102, 2, 3, 300.0, 0.5F});

    const auto base = freight_router::dijkstra_shortest_path(graph, 1, 3);
    REQUIRE(base.weighted_risk.has_value());
    REQUIRE(base.max_edge_risk.has_value());
    REQUIRE(*base.weighted_risk == Catch::Approx(0.4));
    REQUIRE(*base.max_edge_risk == Catch::Approx(0.5));

    const freight_router::RiskField overlay{
        std::unordered_map<freight_router::EdgeId, float>{{101, 0.9F}, {102, 0.2F}}
    };
    const auto overridden = freight_router::dijkstra_shortest_path(graph, 1, 3, overlay);
    REQUIRE(overridden.weighted_risk.has_value());
    REQUIRE(overridden.max_edge_risk.has_value());
    REQUIRE(*overridden.weighted_risk == Catch::Approx(0.375));
    REQUIRE(*overridden.max_edge_risk == Catch::Approx(0.9));
    REQUIRE(overlay.override_count() == 2);
}

TEST_CASE("risk field rejects invalid probabilities", "[routing][risk-field][validation]") {
    REQUIRE_THROWS_AS(
        freight_router::RiskField(
            std::unordered_map<freight_router::EdgeId, float>{{101, 1.1F}}
        ),
        std::invalid_argument
    );
}

TEST_CASE("empty and unavailable routes expose consistent metrics", "[routing][metrics]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});

    const auto empty = freight_router::dijkstra_shortest_path(graph, 1, 1);
    REQUIRE(empty.weighted_risk == 0.0);
    REQUIRE(empty.max_edge_risk == 0.0);

    const auto unavailable = freight_router::dijkstra_shortest_path(graph, 1, 2);
    REQUIRE_FALSE(unavailable.weighted_risk.has_value());
    REQUIRE_FALSE(unavailable.max_edge_risk.has_value());
}
