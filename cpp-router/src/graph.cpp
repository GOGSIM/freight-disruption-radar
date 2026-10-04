#include "freight_router/graph.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace freight_router {

void Graph::reserve(std::size_t node_count, std::size_t edge_count) {
    node_ids_.reserve(node_count);
    edge_ids_.reserve(edge_count);
    adjacency_.reserve(node_count);
}

void Graph::add_node(Node node) {
    if (!node_ids_.insert(node.id).second) {
        throw std::invalid_argument("duplicate node id");
    }
    adjacency_.try_emplace(node.id);
}

void Graph::add_edge(Edge edge) {
    if (!contains_node(edge.from) || !contains_node(edge.to)) {
        throw std::invalid_argument("edge endpoint is missing");
    }
    if (edge_ids_.contains(edge.id)) {
        throw std::invalid_argument("duplicate edge id");
    }
    if (!std::isfinite(edge.distance_m) || edge.distance_m <= 0.0) {
        throw std::invalid_argument("edge distance must be finite and positive");
    }
    if (!std::isfinite(edge.base_risk) || edge.base_risk < 0.0F || edge.base_risk > 1.0F) {
        throw std::invalid_argument("edge risk must be finite and within zero and one");
    }

    edge_ids_.insert(edge.id);
    auto& outgoing = adjacency_.at(edge.from);
    const auto position = std::lower_bound(
        outgoing.begin(),
        outgoing.end(),
        edge.id,
        [](const Edge& existing, EdgeId new_id) {
            return existing.id < new_id;
        }
    );
    outgoing.insert(position, std::move(edge));
    ++edge_count_;
}

bool Graph::contains_node(NodeId id) const {
    return node_ids_.contains(id);
}

const std::vector<Edge>& Graph::outgoing_edges(NodeId id) const {
    return adjacency_.at(id);
}

std::size_t Graph::node_count() const {
    return node_ids_.size();
}

std::size_t Graph::edge_count() const {
    return edge_count_;
}

}
