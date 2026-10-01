#include <limits>
#include <optional>
#include <string>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "freight_router/graph_loader.hpp"

namespace {

struct SnapshotFixture {
    std::string data_pack_id = "dev-mini";
    std::string graph_version = "dev-mini-v1";
    std::vector<freight_router::NodeId> node_ids{1, 2};
    std::vector<double> node_lat{29.75, 29.76};
    std::vector<double> node_lon{-95.4, -95.39};
    std::vector<freight_router::EdgeId> edge_ids{101};
    std::vector<freight_router::NodeId> edge_from{1};
    std::vector<freight_router::NodeId> edge_to{2};
    std::vector<double> edge_distance{1000.0};
    std::vector<float> edge_base_risk{0.1F};

    [[nodiscard]] freight_router::GraphSnapshot snapshot() const {
        return {
            data_pack_id,
            graph_version,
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
    }
};

void require_load_error(
    const freight_router::GraphSnapshot& snapshot,
    freight_router::GraphLoadErrorCode expected_code,
    std::optional<std::size_t> expected_index
) {
    try {
        static_cast<void>(freight_router::build_graph(snapshot));
        FAIL("build_graph accepted an invalid snapshot");
    } catch (const freight_router::GraphLoadError& error) {
        REQUIRE(error.code() == expected_code);
        REQUIRE(error.index() == expected_index);
    }
}

}

TEST_CASE("GraphLoader rejects invalid metadata and array shapes", "[graph-loader]") {
    SnapshotFixture fixture;

    SECTION("metadata") {
        fixture.data_pack_id.clear();
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::invalid_metadata,
            std::nullopt
        );
    }

    SECTION("node arrays") {
        fixture.node_lat.pop_back();
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::node_array_size_mismatch,
            std::nullopt
        );
    }

    SECTION("edge arrays") {
        fixture.edge_to.clear();
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::edge_array_size_mismatch,
            std::nullopt
        );
    }
}

TEST_CASE("GraphLoader rejects invalid node data", "[graph-loader]") {
    SnapshotFixture fixture;

    SECTION("coordinate") {
        fixture.node_lat[1] = std::numeric_limits<double>::quiet_NaN();
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::invalid_coordinate,
            1
        );
    }

    SECTION("duplicate id") {
        fixture.node_ids[1] = fixture.node_ids[0];
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::duplicate_node_id,
            1
        );
    }
}

TEST_CASE("GraphLoader rejects invalid edge data", "[graph-loader]") {
    SnapshotFixture fixture;

    SECTION("duplicate id") {
        fixture.edge_ids.push_back(101);
        fixture.edge_from.push_back(1);
        fixture.edge_to.push_back(2);
        fixture.edge_distance.push_back(1000.0);
        fixture.edge_base_risk.push_back(0.1F);
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::duplicate_edge_id,
            1
        );
    }

    SECTION("missing endpoint") {
        fixture.edge_to[0] = 99;
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::missing_edge_endpoint,
            0
        );
    }

    SECTION("distance") {
        fixture.edge_distance[0] = 0.0;
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::invalid_edge_distance,
            0
        );
    }

    SECTION("risk") {
        fixture.edge_base_risk[0] = 1.1F;
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::invalid_edge_risk,
            0
        );
    }
}

TEST_CASE("GraphLoader preserves the documented validation order", "[graph-loader]") {
    SnapshotFixture fixture;

    SECTION("coordinates precede duplicate node ids") {
        fixture.node_lat[1] = std::numeric_limits<double>::quiet_NaN();
        fixture.node_ids[1] = fixture.node_ids[0];
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::invalid_coordinate,
            1
        );
    }

    SECTION("duplicate edge ids precede missing endpoints") {
        fixture.edge_ids.push_back(101);
        fixture.edge_from.push_back(1);
        fixture.edge_to.push_back(99);
        fixture.edge_distance.push_back(1000.0);
        fixture.edge_base_risk.push_back(0.1F);
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::duplicate_edge_id,
            1
        );
    }

    SECTION("missing endpoints precede invalid distance") {
        fixture.edge_to[0] = 99;
        fixture.edge_distance[0] = 0.0;
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::missing_edge_endpoint,
            0
        );
    }

    SECTION("invalid distance precedes invalid risk") {
        fixture.edge_distance[0] = 0.0;
        fixture.edge_base_risk[0] = 1.1F;
        require_load_error(
            fixture.snapshot(),
            freight_router::GraphLoadErrorCode::invalid_edge_distance,
            0
        );
    }
}
