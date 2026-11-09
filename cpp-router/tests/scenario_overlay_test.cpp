#include <array>
#include <future>
#include <limits>
#include <vector>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "freight_router/routing.hpp"

using namespace freight_router;

namespace {
Graph roads() {
    Graph graph{GraphMetadata{"scenario-test", "v1", 1}};
    for (const auto id : {1, 2, 3, 4}) graph.add_node({id});
    graph.add_edge({-1, 1, 2, 10.0, 0.1F});
    graph.add_edge({0, 2, 4, 10.0, 0.1F});
    graph.add_edge({3, 1, 3, 15.0, 0.2F});
    graph.add_edge({4, 3, 4, 15.0, 0.2F});
    graph.add_edge({5, 2, 1, 10.0, 0.1F});
    return graph;
}
}

TEST_CASE("scenario owns blocked directions and explicit zero overrides", "[scenario-overlay]") {
    const auto graph = roads();
    const std::array<NodeId, 1> target{4};
    const RiskField model{{{-1, 0.9F}, {0, 0.9F}}};
    const ScenarioOverlay empty{graph};
    const ScenarioOverlay blocked{graph, {{-1, 0.0F}}, {-1}};
    const ScenarioOverlay zero{graph, {{-1, 0.0F}, {0, 0.0F}}};
    REQUIRE(dijkstra_shortest_path_to_any(graph, 1, target, model, empty).edges
        == std::vector<EdgeId>{-1, 0});
    REQUIRE(risk_aware_path_to_any(graph, 1, target, model, empty, 2).edges
        == std::vector<EdgeId>{3, 4});
    REQUIRE(risk_aware_path_to_any(graph, 1, target, model, zero, 2).edges
        == std::vector<EdgeId>{-1, 0});
    REQUIRE(dijkstra_shortest_path_to_any(graph, 1, target, model, blocked).edges
        == std::vector<EdgeId>{3, 4});
    const std::array<NodeId, 1> reverse{1};
    REQUIRE(dijkstra_shortest_path_to_any(graph, 2, reverse, model, blocked).edges
        == std::vector<EdgeId>{5});
    REQUIRE(graph.outgoing_edges(1)[0].base_risk == 0.1F);
    REQUIRE(model.risk_for(graph.outgoing_edges(1)[0]) == 0.9F);
    REQUIRE(graph.node_count() == 4);
    REQUIRE(graph.edge_count() == 5);
}

TEST_CASE("scenario status, target set and objective invariants", "[scenario-overlay]") {
    const auto graph = roads();
    const RiskField model;
    const ScenarioOverlay blocked{graph, {}, {-1}};
    const std::array<NodeId, 2> targets{2, 4};
    const auto shortest = dijkstra_shortest_path_to_any(graph, 1, targets, model, blocked);
    REQUIRE(shortest.edges == std::vector<EdgeId>{3, 4});
    REQUIRE(astar_shortest_path_to_any(graph, 1, targets, model, blocked).distance_m
        == shortest.distance_m);
    REQUIRE(risk_aware_path_to_any(graph, 1, targets, model, blocked, 0).edges == shortest.edges);
    const ScenarioOverlay all{graph, {}, {-1, 3}};
    REQUIRE(dijkstra_shortest_path_to_any(graph, 1, targets, model, all).status
        == RouteStatus::unreachable);
    const std::array<NodeId, 1> same{1};
    const auto zero = dijkstra_shortest_path_to_any(graph, 1, same, model, all);
    REQUIRE(zero.found()); REQUIRE(zero.edges.empty()); REQUIRE(zero.distance_m == 0.0);
    REQUIRE(zero.weighted_risk == 0.0); REQUIRE(zero.max_edge_risk == 0.0);
    REQUIRE_THROWS_AS(ScenarioOverlay(graph, {}, {999}), std::invalid_argument);
    REQUIRE_THROWS_AS(ScenarioOverlay(graph, {{999, 0.5F}}), std::invalid_argument);
    REQUIRE_THROWS_AS(ScenarioOverlay(graph, {{-1, std::numeric_limits<float>::quiet_NaN()}}),
        std::invalid_argument);
    const auto another_graph = roads();
    REQUIRE_THROWS_AS(dijkstra_shortest_path_to_any(another_graph, 1, same, model, blocked),
        std::invalid_argument);
    REQUIRE_THROWS_AS(risk_aware_path_to_any(graph, 1, same, model, all, -1), std::invalid_argument);
}

TEST_CASE("simultaneous scenarios share a const graph without leaking request state", "[scenario-overlay]") {
    const auto graph = roads();
    const RiskField model;
    const auto baseline = dijkstra_shortest_path(graph, 1, 4);
    auto run = [&](bool block) {
        const ScenarioOverlay scenario{graph, {}, block ? std::unordered_set<EdgeId>{-1}
                                                      : std::unordered_set<EdgeId>{3}};
        for (int i = 0; i < 100; ++i) {
            const std::array<NodeId, 1> targets{4};
            const auto result = dijkstra_shortest_path_to_any(graph, 1, targets, model, scenario);
            const auto expected = block ? std::vector<EdgeId>{3, 4} : std::vector<EdgeId>{-1, 0};
            if (result.edges != expected) return false;
        }
        return true;
    };
    auto a = std::async(std::launch::async, run, true);
    auto b = std::async(std::launch::async, run, false);
    REQUIRE(a.get()); REQUIRE(b.get());
    REQUIRE(dijkstra_shortest_path(graph, 1, 4).edges == baseline.edges);
    REQUIRE(graph.metadata()->graph_version == "v1");
}
