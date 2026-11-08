#pragma once

#include <cstddef>
#include <optional>
#include <string>
#include <utility>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "freight_router/types.hpp"

namespace freight_router {

struct Node {
    NodeId id;
    double latitude_deg = 0.0;
    double longitude_deg = 0.0;
    bool has_coordinates = false;
};

struct Edge {
    EdgeId id;
    NodeId from;
    NodeId to;
    double distance_m;
    float base_risk;
};

struct GraphMetadata {
    std::string data_pack_id;
    std::string graph_version;
    std::int64_t network_release_id;
};

class Graph {
public:
    Graph() = default;
    explicit Graph(GraphMetadata metadata) : metadata_(std::move(metadata)) {}
    [[nodiscard]] const std::optional<GraphMetadata>& metadata() const noexcept {
        return metadata_;
    }
    void reserve(std::size_t node_count, std::size_t edge_count);
    void add_node(Node node);
    void add_edge(Edge edge);
    [[nodiscard]] bool contains_node(NodeId id) const;
    [[nodiscard]] bool contains_edge(EdgeId id) const;
    [[nodiscard]] const Node& node(NodeId id) const;
    [[nodiscard]] const std::vector<Edge>& outgoing_edges(NodeId id) const;
    [[nodiscard]] std::size_t node_count() const;
    [[nodiscard]] std::size_t edge_count() const;
    [[nodiscard]] double heuristic_scale() const noexcept;

private:
    std::optional<GraphMetadata> metadata_;
    std::unordered_map<NodeId, Node> nodes_;
    std::unordered_set<EdgeId> edge_ids_;
    std::unordered_map<NodeId, std::vector<Edge>> adjacency_;
    std::size_t edge_count_ = 0;
    double heuristic_scale_ = 1.0;
};

}
