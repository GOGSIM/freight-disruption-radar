#include <string>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/graph_loader.hpp"
#include "freight_router/routing.hpp"

namespace {

struct RoadSnapshotFixture {
    std::string data_pack_id = "road-network-acceptance";
    std::string graph_version = "road-network-acceptance-v1";
    std::vector<freight_router::NodeId> node_ids{
        8'000'000'001,
        8'000'000'002,
        8'000'000'003,
        8'000'000'004,
        8'000'000'005,
        8'000'000'006,
    };
    std::vector<double> node_lat{29.7500, 29.7510, 29.7520, 29.7530, 29.7515, 29.7600};
    std::vector<double> node_lon{-95.4000, -95.3990, -95.3980, -95.3970, -95.3975, -95.3900};
    std::vector<freight_router::EdgeId> edge_ids{
        9'000'000'001,
        9'000'000'002,
        9'000'000'003,
        9'000'000'004,
        9'000'000'005,
        9'000'000'006,
    };
    std::vector<freight_router::NodeId> edge_from{
        8'000'000'001,
        8'000'000'002,
        8'000'000'003,
        8'000'000'001,
        8'000'000'005,
        8'000'000'004,
    };
    std::vector<freight_router::NodeId> edge_to{
        8'000'000'002,
        8'000'000'003,
        8'000'000'004,
        8'000'000'005,
        8'000'000'004,
        8'000'000'003,
    };
    std::vector<double> edge_distance{120.0, 80.0, 100.0, 150.0, 300.0, 100.0};
    std::vector<float> edge_base_risk{0.1F, 0.1F, 0.1F, 0.0F, 0.0F, 0.1F};

    [[nodiscard]] freight_router::GraphSnapshot snapshot() const {
        return {
            data_pack_id,
            graph_version,
            42,
            node_ids,
            node_lat,
            node_lon,
            edge_ids,
            edge_from,
            edge_to,
            edge_distance,
            edge_base_risk,
        };
    }
};

}

TEST_CASE(
    "Dijkstra preserves sparse road IDs and ordered edge metrics",
    "[dijkstra][road-graph][contract]"
) {
    const RoadSnapshotFixture fixture;
    const freight_router::Graph graph = freight_router::build_graph(fixture.snapshot());

    const auto route = freight_router::dijkstra_shortest_path(
        graph,
        8'000'000'001,
        8'000'000'004
    );

    REQUIRE(route.status == freight_router::RouteStatus::ok);
    REQUIRE(
        route.nodes
        == std::vector<freight_router::NodeId>{
            8'000'000'001,
            8'000'000'002,
            8'000'000'003,
            8'000'000'004,
        }
    );
    REQUIRE(
        route.edges
        == std::vector<freight_router::EdgeId>{
            9'000'000'001,
            9'000'000'002,
            9'000'000'003,
        }
    );
    REQUIRE(route.distance_m == 300.0);
}

TEST_CASE(
    "Road graph routing respects one-way and disconnected components",
    "[dijkstra][road-graph][one-way]"
) {
    const RoadSnapshotFixture fixture;
    const freight_router::Graph graph = freight_router::build_graph(fixture.snapshot());

    const auto reverse = freight_router::dijkstra_shortest_path(
        graph,
        8'000'000'004,
        8'000'000'001
    );
    const auto disconnected = freight_router::dijkstra_shortest_path(
        graph,
        8'000'000'001,
        8'000'000'006
    );

    REQUIRE(reverse.status == freight_router::RouteStatus::unreachable);
    REQUIRE(reverse.edges.empty());
    REQUIRE_FALSE(reverse.distance_m.has_value());
    REQUIRE(disconnected.status == freight_router::RouteStatus::unreachable);
    REQUIRE(disconnected.nodes.empty());
    REQUIRE(disconnected.edges.empty());
    REQUIRE_FALSE(disconnected.distance_m.has_value());
}
