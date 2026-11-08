#include "freight_router/graph_loader.hpp"

#include <cmath>
#include <optional>
#include <string>
#include <unordered_set>
#include <utility>

namespace freight_router {
namespace {

[[noreturn]] void reject(
    GraphLoadErrorCode code,
    std::optional<std::size_t> index,
    std::string message
) {
    throw GraphLoadError(code, index, std::move(message));
}

}

Graph build_graph(const GraphSnapshot& snapshot) {
    if (snapshot.data_pack_id.empty() || snapshot.graph_version.empty()) {
        reject(
            GraphLoadErrorCode::invalid_metadata,
            std::nullopt,
            "data_pack_id and graph_version must not be empty"
        );
    }

    if (snapshot.node_ids.size() != snapshot.node_lat.size()
        || snapshot.node_ids.size() != snapshot.node_lon.size()) {
        reject(
            GraphLoadErrorCode::node_array_size_mismatch,
            std::nullopt,
            "node snapshot arrays must have equal lengths"
        );
    }

    if (snapshot.edge_ids.size() != snapshot.edge_from.size()
        || snapshot.edge_ids.size() != snapshot.edge_to.size()
        || snapshot.edge_ids.size() != snapshot.edge_distance.size()
        || snapshot.edge_ids.size() != snapshot.edge_base_risk.size()) {
        reject(
            GraphLoadErrorCode::edge_array_size_mismatch,
            std::nullopt,
            "edge snapshot arrays must have equal lengths"
        );
    }

    for (std::size_t index = 0; index < snapshot.node_ids.size(); ++index) {
        const double latitude = snapshot.node_lat[index];
        const double longitude = snapshot.node_lon[index];
        if (!std::isfinite(latitude) || !std::isfinite(longitude)
            || latitude < -90.0 || latitude > 90.0
            || longitude < -180.0 || longitude > 180.0) {
            reject(
                GraphLoadErrorCode::invalid_coordinate,
                index,
                "node coordinate must be finite and within latitude/longitude bounds"
            );
        }
    }

    std::unordered_set<NodeId> node_ids;
    node_ids.reserve(snapshot.node_ids.size());
    for (std::size_t index = 0; index < snapshot.node_ids.size(); ++index) {
        if (!node_ids.insert(snapshot.node_ids[index]).second) {
            reject(GraphLoadErrorCode::duplicate_node_id, index, "duplicate node id");
        }
    }

    std::unordered_set<EdgeId> edge_ids;
    edge_ids.reserve(snapshot.edge_ids.size());
    for (std::size_t index = 0; index < snapshot.edge_ids.size(); ++index) {
        if (!edge_ids.insert(snapshot.edge_ids[index]).second) {
            reject(GraphLoadErrorCode::duplicate_edge_id, index, "duplicate edge id");
        }
    }

    for (std::size_t index = 0; index < snapshot.edge_ids.size(); ++index) {
        if (!node_ids.contains(snapshot.edge_from[index])
            || !node_ids.contains(snapshot.edge_to[index])) {
            reject(
                GraphLoadErrorCode::missing_edge_endpoint,
                index,
                "edge endpoint is missing from node_ids"
            );
        }
    }

    for (std::size_t index = 0; index < snapshot.edge_ids.size(); ++index) {
        const double distance = snapshot.edge_distance[index];
        if (!std::isfinite(distance) || distance <= 0.0) {
            reject(
                GraphLoadErrorCode::invalid_edge_distance,
                index,
                "edge distance must be finite and positive"
            );
        }
    }

    for (std::size_t index = 0; index < snapshot.edge_ids.size(); ++index) {
        const float risk = snapshot.edge_base_risk[index];
        if (!std::isfinite(risk) || risk < 0.0F || risk > 1.0F) {
            reject(
                GraphLoadErrorCode::invalid_edge_risk,
                index,
                "edge risk must be finite and within zero and one"
            );
        }
    }

    Graph graph{GraphMetadata{
        std::string(snapshot.data_pack_id),
        std::string(snapshot.graph_version),
        snapshot.network_release_id,
    }};
    graph.reserve(snapshot.node_ids.size(), snapshot.edge_ids.size());
    for (std::size_t index = 0; index < snapshot.node_ids.size(); ++index) {
        graph.add_node({
            snapshot.node_ids[index],
            snapshot.node_lat[index],
            snapshot.node_lon[index],
            true,
        });
    }
    for (std::size_t index = 0; index < snapshot.edge_ids.size(); ++index) {
        graph.add_edge({
            snapshot.edge_ids[index],
            snapshot.edge_from[index],
            snapshot.edge_to[index],
            snapshot.edge_distance[index],
            snapshot.edge_base_risk[index],
        });
    }
    return graph;
}

}
