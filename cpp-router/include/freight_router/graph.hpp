#pragma once

#include <cstddef>
#include <vector>

#include "freight_router/types.hpp"

namespace freight_router {

struct Edge {
    EdgeId id;
    NodeId from;
    NodeId to;
    double distance_m;
    float base_risk;
};

class Graph {
public:
    void add_edge(Edge edge);
    [[nodiscard]] std::size_t edge_count() const;

private:
    std::vector<Edge> edges_;
};

}  // namespace freight_router

