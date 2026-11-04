#include <array>
#include <cmath>
#include <functional>
#include <limits>
#include <stdexcept>
#include <vector>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "freight_router/routing.hpp"

namespace {
using Search = std::function<freight_router::RouteResult(
    const freight_router::Graph&, freight_router::NodeId, freight_router::NodeId)>;

const std::array<Search, 3> searches{
    [](const auto& graph, auto source, auto target) {
        return freight_router::dijkstra_shortest_path(graph, source, target);
    },
    [](const auto& graph, auto source, auto target) {
        return freight_router::astar_shortest_path(graph, source, target);
    },
    [](const auto& graph, auto source, auto target) {
        return freight_router::risk_aware_path(graph, source, target, 2.0);
    },
};

void require_missing_result(const freight_router::RouteResult& result,
                            freight_router::RouteStatus status) {
    REQUIRE(result.status == status);
    REQUIRE_FALSE(result.found());
    REQUIRE(result.nodes.empty());
    REQUIRE(result.edges.empty());
    REQUIRE_FALSE(result.distance_m.has_value());
    REQUIRE_FALSE(result.weighted_risk.has_value());
    REQUIRE_FALSE(result.max_edge_risk.has_value());
}
}

TEST_CASE("all router objectives preserve empty invalid unreachable and zero results", "[stability]") {
    constexpr auto minimum = std::numeric_limits<freight_router::NodeId>::min();
    constexpr auto maximum = std::numeric_limits<freight_router::NodeId>::max();
    freight_router::Graph graph;
    graph.add_node({minimum}); graph.add_node({0}); graph.add_node({maximum}); graph.add_node({7});
    graph.add_edge({-1, minimum, 0, 1.0, 0.5F});
    graph.add_edge({0, 0, maximum, 2.0, 0.5F});
    for (std::size_t index = 0; index < searches.size(); ++index) {
        CAPTURE(index);
        const auto& search = searches[index];
        require_missing_result(search(freight_router::Graph{}, 0, 0), freight_router::RouteStatus::invalid_source);
        require_missing_result(search(graph, 8, 9), freight_router::RouteStatus::invalid_source);
        require_missing_result(search(graph, minimum, 9), freight_router::RouteStatus::invalid_target);
        require_missing_result(search(graph, maximum, minimum), freight_router::RouteStatus::unreachable);
        require_missing_result(search(graph, minimum, 7), freight_router::RouteStatus::unreachable);
        const auto zero = search(graph, minimum, minimum);
        REQUIRE(zero.found());
        REQUIRE(zero.nodes == std::vector<freight_router::NodeId>{minimum});
        REQUIRE(zero.edges.empty());
        REQUIRE(zero.distance_m == 0.0);
        REQUIRE(zero.weighted_risk == 0.0);
        REQUIRE(zero.max_edge_risk == 0.0);
        const auto result = search(graph, minimum, maximum);
        REQUIRE(result.found());
        REQUIRE(result.nodes == std::vector<freight_router::NodeId>{minimum, 0, maximum});
        REQUIRE(result.edges == std::vector<freight_router::EdgeId>{-1, 0});
        REQUIRE(result.distance_m == 3.0);
        REQUIRE(result.weighted_risk == 0.5);
        REQUIRE(result.max_edge_risk == 0.5);
        REQUIRE(graph.node_count() == 4);
        REQUIRE(graph.edge_count() == 2);
    }
}

TEST_CASE("tiny finite distances retain their weighted risk", "[stability][numeric]") {
    freight_router::Graph graph;
    graph.add_node({1}); graph.add_node({2});
    graph.add_edge({1, 1, 2, std::numeric_limits<double>::denorm_min(), 0.5F});
    for (const auto& search : searches) {
        const auto result = search(graph, 1, 2);
        REQUIRE(result.distance_m == std::numeric_limits<double>::denorm_min());
        REQUIRE(result.weighted_risk == Catch::Approx(0.5));
        REQUIRE(result.max_edge_risk == 0.5);
    }
}

TEST_CASE("reconstruction never returns nonfinite distance after rounding", "[stability][numeric]") {
    freight_router::Graph graph;
    for (freight_router::NodeId node = 0; node <= 5; ++node) graph.add_node({node});
    graph.add_edge({1, 0, 1, std::numeric_limits<double>::max(), 0.0F});
    for (freight_router::NodeId node = 1; node < 5; ++node) {
        graph.add_edge({node + 1, node, node + 1, std::ldexp(1.0, 969), 0.0F});
    }
    for (const auto& search : searches) {
        REQUIRE_THROWS_AS(search(graph, 0, 5), std::invalid_argument);
        // A rejected numeric query cannot poison subsequent queries on this graph.
        const auto short_route = search(graph, 4, 5);
        REQUIRE(short_route.found());
        REQUIRE(std::isfinite(*short_route.distance_m));
        REQUIRE(short_route.weighted_risk == 0.0);
    }
}
