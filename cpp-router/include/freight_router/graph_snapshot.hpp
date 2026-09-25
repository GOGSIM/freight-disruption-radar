#pragma once

#include <cstdint>
#include <span>
#include <string_view>

#include "freight_router/types.hpp"

namespace freight_router {

// Non-owning, typed boundary for one batch load from Python into the router.
// The producer must keep every referenced buffer alive for the duration of a
// build_router call. Validation and graph construction belong to Week 1+.
struct GraphSnapshot {
    std::string_view data_pack_id;
    std::string_view graph_version;
    std::string_view network_release_id;

    std::span<const NodeId> node_ids;
    std::span<const double> node_lat;
    std::span<const double> node_lon;

    std::span<const EdgeId> edge_ids;
    std::span<const NodeId> edge_from;
    std::span<const NodeId> edge_to;
    std::span<const double> edge_distance;
    std::span<const float> edge_base_risk;

    [[nodiscard]] std::int64_t node_count() const noexcept {
        return static_cast<std::int64_t>(node_ids.size());
    }

    [[nodiscard]] std::int64_t edge_count() const noexcept {
        return static_cast<std::int64_t>(edge_ids.size());
    }
};

}  // namespace freight_router
