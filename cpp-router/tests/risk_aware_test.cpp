#include <limits>
#include <stdexcept>
#include <unordered_map>
#include <vector>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "freight_router/routing.hpp"

namespace {

freight_router::Graph make_alternative_graph() {
    freight_router::Graph graph;
    for (freight_router::NodeId node = 1; node <= 5; ++node) {
        graph.add_node({node});
    }
    graph.add_edge({101, 1, 2, 100.0, 0.05F});
    graph.add_edge({102, 2, 4, 100.0, 0.05F});
    graph.add_edge({201, 1, 3, 130.0, 0.10F});
    graph.add_edge({202, 3, 4, 130.0, 0.10F});
    return graph;
}

freight_router::RiskField high_risk_shortcut() {
    return freight_router::RiskField{
        std::unordered_map<freight_router::EdgeId, float>{{101, 0.9F}, {102, 0.9F}}
    };
}

freight_router::Graph make_dev_mini_graph() {
    freight_router::Graph graph;
    for (freight_router::NodeId node = 1; node <= 6; ++node) {
        graph.add_node({node});
    }
    graph.add_edge({101, 1, 2, 1000.0, 0.1F});
    graph.add_edge({103, 2, 3, 1000.0, 0.81F});
    graph.add_edge({105, 3, 6, 1000.0, 0.12F});
    graph.add_edge({107, 1, 4, 1200.0, 0.15F});
    graph.add_edge({109, 4, 5, 1200.0, 0.18F});
    graph.add_edge({111, 5, 6, 1200.0, 0.2F});
    return graph;
}

}

TEST_CASE("risk_lambda_zero", "[routing][risk-aware][acceptance]") {
    const auto graph = make_alternative_graph();
    const auto overlay = high_risk_shortcut();

    const auto shortest = freight_router::dijkstra_shortest_path(graph, 1, 4, overlay);
    const auto safest = freight_router::risk_aware_path(graph, 1, 4, overlay, 0.0);

    REQUIRE(safest.status == freight_router::RouteStatus::ok);
    REQUIRE(safest.nodes == shortest.nodes);
    REQUIRE(safest.edges == shortest.edges);
    REQUIRE(safest.distance_m == shortest.distance_m);
    REQUIRE(safest.weighted_risk == shortest.weighted_risk);
    REQUIRE(safest.max_edge_risk == shortest.max_edge_risk);
}

TEST_CASE("risk lambda zero preserves Dijkstra tie-breaking", "[routing][risk-aware]") {
    freight_router::Graph graph;
    graph.add_node({1, 0.0, 0.0, true});
    graph.add_node({2, 1.0, 0.0, true});
    graph.add_node({3, 0.0, 0.5, true});
    graph.add_node({4, 0.0, 1.0, true});
    graph.add_edge({101, 1, 2, 10.0, 0.1F});
    graph.add_edge({102, 2, 4, 10.0, 0.1F});
    graph.add_edge({201, 1, 3, 10.0, 0.1F});
    graph.add_edge({202, 3, 4, 10.0, 0.1F});

    const auto shortest = freight_router::dijkstra_shortest_path(graph, 1, 4);
    const auto lambda_zero = freight_router::risk_aware_path(graph, 1, 4, 0.0);

    REQUIRE(shortest.edges == std::vector<freight_router::EdgeId>{101, 102});
    REQUIRE(lambda_zero.edges == shortest.edges);
    REQUIRE(lambda_zero.nodes == shortest.nodes);
    REQUIRE(lambda_zero.distance_m == shortest.distance_m);
}

TEST_CASE("high_risk_edge_avoided", "[routing][risk-aware][acceptance]") {
    const auto graph = make_alternative_graph();
    const auto overlay = high_risk_shortcut();

    const auto shortest = freight_router::dijkstra_shortest_path(graph, 1, 4, overlay);
    const auto safest = freight_router::risk_aware_path(graph, 1, 4, overlay, 2.0);

    REQUIRE(shortest.edges == std::vector<freight_router::EdgeId>{101, 102});
    REQUIRE(shortest.distance_m == 200.0);
    REQUIRE(*shortest.weighted_risk == Catch::Approx(0.9));
    REQUIRE(*shortest.max_edge_risk == Catch::Approx(0.9));
    REQUIRE(safest.edges == std::vector<freight_router::EdgeId>{201, 202});
    REQUIRE(safest.distance_m == 260.0);
    REQUIRE(*safest.weighted_risk == Catch::Approx(0.1));
    REQUIRE(*safest.max_edge_risk == Catch::Approx(0.1));
}

TEST_CASE("dev-mini risk-aware route matches the versioned fixture", "[routing][risk-aware]") {
    const auto graph = make_dev_mini_graph();

    const auto shortest = freight_router::dijkstra_shortest_path(graph, 1, 6);
    const auto safest = freight_router::risk_aware_path(graph, 1, 6, 2.0);

    REQUIRE(shortest.edges == std::vector<freight_router::EdgeId>{101, 103, 105});
    REQUIRE(shortest.distance_m == 3000.0);
    REQUIRE(safest.edges == std::vector<freight_router::EdgeId>{107, 109, 111});
    REQUIRE(safest.distance_m == 3600.0);
    REQUIRE(*safest.weighted_risk == Catch::Approx(0.1766666667));
    REQUIRE(*safest.max_edge_risk == Catch::Approx(0.2));
}

TEST_CASE("partial overlays fall back to immutable base risk", "[routing][risk-aware]") {
    const auto graph = make_alternative_graph();
    const freight_router::RiskField partial{
        std::unordered_map<freight_router::EdgeId, float>{{101, 0.45F}}
    };

    const auto route = freight_router::dijkstra_shortest_path(graph, 1, 4, partial);

    REQUIRE(route.edges == std::vector<freight_router::EdgeId>{101, 102});
    REQUIRE(*route.weighted_risk == Catch::Approx(0.25));
    REQUIRE(*route.max_edge_risk == Catch::Approx(0.45));
}

TEST_CASE("risk overlays remain scoped to one search", "[routing][risk-aware]") {
    const auto graph = make_alternative_graph();

    const auto overridden = freight_router::risk_aware_path(
        graph, 1, 4, high_risk_shortcut(), 2.0
    );
    const auto base = freight_router::risk_aware_path(graph, 1, 4, 2.0);

    REQUIRE(overridden.edges == std::vector<freight_router::EdgeId>{201, 202});
    REQUIRE(base.edges == std::vector<freight_router::EdgeId>{101, 102});
    REQUIRE(graph.contains_edge(101));
    REQUIRE(graph.contains_edge(202));
    REQUIRE_FALSE(graph.contains_edge(999));
}

TEST_CASE("risk-aware routing validates lambda and finite cost", "[routing][risk-aware]") {
    const auto graph = make_alternative_graph();
    REQUIRE_THROWS_AS(
        freight_router::risk_aware_path(graph, 1, 4, -1.0),
        std::invalid_argument
    );
    REQUIRE_THROWS_AS(
        freight_router::risk_aware_path(
            graph, 1, 4, std::numeric_limits<double>::infinity()
        ),
        std::invalid_argument
    );
    REQUIRE_THROWS_AS(
        freight_router::risk_aware_path(
            graph, 1, 4, std::numeric_limits<double>::quiet_NaN()
        ),
        std::invalid_argument
    );

    const freight_router::RiskField maximum_risk{
        std::unordered_map<freight_router::EdgeId, float>{{101, 1.0F}}
    };
    REQUIRE_THROWS_AS(
        freight_router::risk_aware_path(
            graph,
            1,
            4,
            maximum_risk,
            std::numeric_limits<double>::max()
        ),
        std::invalid_argument
    );
}

TEST_CASE("risk-aware routing preserves endpoint statuses", "[routing][risk-aware]") {
    const auto graph = make_alternative_graph();

    const auto same_node = freight_router::risk_aware_path(graph, 1, 1, 2.0);
    REQUIRE(same_node.status == freight_router::RouteStatus::ok);
    REQUIRE(same_node.edges.empty());
    REQUIRE(same_node.distance_m == 0.0);
    REQUIRE(same_node.weighted_risk == 0.0);
    REQUIRE(same_node.max_edge_risk == 0.0);

    REQUIRE(
        freight_router::risk_aware_path(graph, 1, 5, 2.0).status
        == freight_router::RouteStatus::unreachable
    );
    REQUIRE(
        freight_router::risk_aware_path(graph, -1, 4, 2.0).status
        == freight_router::RouteStatus::invalid_source
    );
    REQUIRE(
        freight_router::risk_aware_path(graph, 1, -1, 2.0).status
        == freight_router::RouteStatus::invalid_target
    );
}
