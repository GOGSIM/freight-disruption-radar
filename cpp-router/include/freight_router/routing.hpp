#pragma once

#include <optional>
#include <vector>

#include "freight_router/graph.hpp"

namespace freight_router {

enum class RouteStatus {
    ok,
    invalid_source,
    invalid_target,
    unreachable,
};

struct RouteResult {
    RouteStatus status;
    std::vector<NodeId> nodes;
    std::vector<EdgeId> edges;
    std::optional<double> distance_m;

    [[nodiscard]] bool found() const noexcept {
        return status == RouteStatus::ok;
    }
};

[[nodiscard]] RouteResult dijkstra_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target
);

}
