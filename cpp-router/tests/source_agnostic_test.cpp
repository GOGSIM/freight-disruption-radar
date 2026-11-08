#include <cmath>
#include <limits>
#include <string>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/graph_loader.hpp"
#include "freight_router/routing.hpp"

TEST_CASE("snapshot identity owns its strings and manual graphs have no invented identity", "[identity]") {
    REQUIRE_FALSE(freight_router::Graph{}.metadata().has_value());
    std::string pack = "arbitrary-pack";
    std::string version = "release-a";
    const std::vector<freight_router::NodeId> nodes{-1, 0};
    const std::vector<double> lat{51.0, 51.1}, lon{5.0, 5.1};
    const std::vector<freight_router::EdgeId> edges{std::numeric_limits<std::int64_t>::min()};
    const std::vector<freight_router::NodeId> from{-1}, to{0};
    const std::vector<double> distance{100.0};
    const std::vector<float> risk{0.0F};
    auto graph = freight_router::build_graph({pack, version, 72, nodes, lat, lon,
        edges, from, to, distance, risk});
    pack.assign(100, 'x');
    version.clear();
    REQUIRE(graph.metadata()->data_pack_id == "arbitrary-pack");
    REQUIRE(graph.metadata()->graph_version == "release-a");
    REQUIRE(graph.metadata()->network_release_id == 72);
    REQUIRE(freight_router::dijkstra_shortest_path(graph, -1, 0).edges == edges);
}

TEST_CASE("the same algorithms accept global coordinates and independent graph versions", "[source-agnostic]") {
    const std::vector<std::pair<double, double>> positions{
        {51.9, 4.4}, {-33.9, 151.2}, {0.0, 0.0}, {89.0, 179.99}, {-89.0, -179.99}};
    for (const auto& [latitude, longitude] : positions) {
        freight_router::Graph first{{"arbitrary", "a", 1}};
        freight_router::Graph second{{"arbitrary", "b", 2}};
        for (auto* graph : {&first, &second}) {
            graph->add_node({-1, latitude, longitude, true});
            graph->add_node({0, latitude, longitude > 0 ? longitude - 0.01 : longitude + 0.01, true});
            graph->add_node({std::numeric_limits<std::int64_t>::max(), latitude, longitude, true});
        }
        first.add_edge({0, -1, 0, 120.0, 0.2F});
        second.add_edge({0, -1, 0, 240.0, 0.2F});
        for (const auto* graph : {&first, &second}) {
            const auto dijkstra = freight_router::dijkstra_shortest_path(*graph, -1, 0);
            const auto astar = freight_router::astar_shortest_path(*graph, -1, 0);
            REQUIRE(dijkstra.status == freight_router::RouteStatus::ok);
            REQUIRE(astar.distance_m == dijkstra.distance_m);
            REQUIRE(freight_router::dijkstra_shortest_path(*graph, 0, -1).status
                == freight_router::RouteStatus::unreachable);
        }
        REQUIRE(first.metadata()->graph_version == "a");
        REQUIRE(second.metadata()->graph_version == "b");
        REQUIRE(freight_router::dijkstra_shortest_path(first, -1, 0).distance_m == 120.0);
    }
}
