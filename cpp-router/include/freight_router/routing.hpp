#pragma once

#include <optional>
#include <vector>

#include "freight_router/graph.hpp"

namespace freight_router {

struct Route {
    std::vector<NodeId> nodes;
    std::vector<EdgeId> edges;
    double distance_m;
};

[[nodiscard]] std::optional<Route> dijkstra_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target
);

}
