#include <array>
#include <cstdint>
#include <string>
#include <type_traits>
#include <utility>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/graph.hpp"
#include "freight_router/graph_loader.hpp"
#include "freight_router/graph_snapshot.hpp"

TEST_CASE("the C++ routing skeleton links and stores an edge", "[smoke]") {
    freight_router::Graph graph;
    graph.add_node({1});
    graph.add_node({2});
    graph.add_node({3});
    graph.add_edge({101, 1, 2, 1000.0, 0.1F});
    graph.add_edge({103, 2, 3, 1000.0, 0.81F});

    REQUIRE(graph.node_count() == 3);
    REQUIRE(graph.edge_count() == 2);
}

TEST_CASE("GraphSnapshot exposes the agreed typed batch boundary", "[smoke][contract]") {
    STATIC_REQUIRE(std::is_same_v<freight_router::NodeId, std::int64_t>);
    STATIC_REQUIRE(std::is_same_v<freight_router::EdgeId, std::int64_t>);

    const std::array<freight_router::NodeId, 2> node_ids{1, 2};
    const std::array<double, 2> node_lat{55.75, 59.93};
    const std::array<double, 2> node_lon{37.62, 30.31};
    const std::array<freight_router::EdgeId, 1> edge_ids{101};
    const std::array<freight_router::NodeId, 1> edge_from{1};
    const std::array<freight_router::NodeId, 1> edge_to{2};
    const std::array<double, 1> edge_distance{635000.0};
    const std::array<float, 1> edge_base_risk{0.1F};

    const freight_router::GraphSnapshot snapshot{
        "dev-mini",
        "v0",
        1,
        node_ids,
        node_lat,
        node_lon,
        edge_ids,
        edge_from,
        edge_to,
        edge_distance,
        edge_base_risk,
    };

    REQUIRE(snapshot.node_count() == 2);
    REQUIRE(snapshot.edge_count() == 1);
    REQUIRE(snapshot.edge_ids.front() == 101);
    REQUIRE(snapshot.network_release_id == 1);

    const freight_router::Graph graph = freight_router::build_graph(snapshot);
    REQUIRE(graph.node_count() == 2);
    REQUIRE(graph.edge_count() == 1);
    REQUIRE(graph.outgoing_edges(1).front().id == 101);
}

TEST_CASE("GraphLoader exposes the agreed public signature", "[smoke][contract]") {
    STATIC_REQUIRE(std::is_same_v<
        decltype(freight_router::build_graph(
            std::declval<const freight_router::GraphSnapshot&>()
        )),
        freight_router::Graph
    >);

    const std::array<freight_router::NodeId, 2> node_ids{1, 2};
    const std::array<double, 2> node_lat{55.75, 59.93};
    const std::array<double, 2> node_lon{37.62, 30.31};
    const std::array<freight_router::EdgeId, 1> edge_ids{101};
    const std::array<freight_router::NodeId, 1> edge_from{1};
    const std::array<freight_router::NodeId, 1> edge_to{2};
    const std::array<double, 1> edge_distance{635000.0};
    const std::array<float, 1> edge_base_risk{0.1F};
    const freight_router::GraphSnapshot snapshot{
        "dev-mini",
        "v0",
        1,
        node_ids,
        node_lat,
        node_lon,
        edge_ids,
        edge_from,
        edge_to,
        edge_distance,
        edge_base_risk,
    };

    const freight_router::Graph graph = freight_router::build_graph(snapshot);
    REQUIRE(graph.node_count() == 2);
    REQUIRE(graph.edge_count() == 1);
    REQUIRE(graph.outgoing_edges(1).front().id == 101);
}

TEST_CASE("GraphLoadError preserves its code and index", "[smoke][contract]") {
    const freight_router::GraphLoadError error{
        freight_router::GraphLoadErrorCode::duplicate_edge_id,
        7,
        "duplicate edge id",
    };

    REQUIRE(error.code() == freight_router::GraphLoadErrorCode::duplicate_edge_id);
    REQUIRE(error.index() == 7);
    REQUIRE(std::string{error.what()} == "duplicate edge id");
}
