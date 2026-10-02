#pragma once

#include <cstddef>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>

#include "freight_router/graph.hpp"
#include "freight_router/graph_snapshot.hpp"

namespace freight_router {

enum class GraphLoadErrorCode {
    invalid_metadata,
    node_array_size_mismatch,
    edge_array_size_mismatch,
    duplicate_node_id,
    duplicate_edge_id,
    missing_edge_endpoint,
    invalid_coordinate,
    invalid_edge_distance,
    invalid_edge_risk,
};

class GraphLoadError final : public std::invalid_argument {
public:
    GraphLoadError(
        GraphLoadErrorCode code,
        std::optional<std::size_t> index,
        std::string message
    )
        : std::invalid_argument(std::move(message)), code_(code), index_(index) {}

    [[nodiscard]] GraphLoadErrorCode code() const noexcept {
        return code_;
    }

    [[nodiscard]] std::optional<std::size_t> index() const noexcept {
        return index_;
    }

private:
    GraphLoadErrorCode code_;
    std::optional<std::size_t> index_;
};

[[nodiscard]] Graph build_graph(const GraphSnapshot& snapshot);

}
