#pragma once

#include <cstddef>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "freight_router/types.hpp"

namespace freight_router {

struct Node {
    NodeId id;
};

struct Edge {
    EdgeId id;
    NodeId from;
    NodeId to;
    double distance_m;
    float base_risk;
};

class Graph {
public:
    void reserve(std::size_t node_count, std::size_t edge_count);
    void add_node(Node node);
    void add_edge(Edge edge);
    [[nodiscard]] bool contains_node(NodeId id) const;
    [[nodiscard]] const std::vector<Edge>& outgoing_edges(NodeId id) const;
    [[nodiscard]] std::size_t node_count() const;
    [[nodiscard]] std::size_t edge_count() const;

private:
    std::unordered_set<NodeId> node_ids_;
    std::unordered_set<EdgeId> edge_ids_;
    std::unordered_map<NodeId, std::vector<Edge>> adjacency_;
    std::size_t edge_count_ = 0;
};

}
