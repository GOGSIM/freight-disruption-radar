#include "freight_router/graph.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <stdexcept>
#include <utility>

namespace freight_router {
namespace {

double haversine_distance_m(const Node& from, const Node& to) {
    constexpr double earth_radius_m = 6'371'000.0;
    constexpr double degrees_to_radians = std::numbers::pi / 180.0;
    const double from_lat = from.latitude_deg * degrees_to_radians;
    const double to_lat = to.latitude_deg * degrees_to_radians;
    const double delta_lat = (to.latitude_deg - from.latitude_deg) * degrees_to_radians;
    const double delta_lon = (to.longitude_deg - from.longitude_deg) * degrees_to_radians;
    const double sin_lat = std::sin(delta_lat / 2.0);
    const double sin_lon = std::sin(delta_lon / 2.0);
    const double a = std::clamp(
        sin_lat * sin_lat + std::cos(from_lat) * std::cos(to_lat) * sin_lon * sin_lon,
        0.0,
        1.0
    );
    return earth_radius_m * 2.0 * std::atan2(std::sqrt(a), std::sqrt(1.0 - a));
}

}

void Graph::reserve(std::size_t node_count, std::size_t edge_count) {
    nodes_.reserve(node_count);
    edge_ids_.reserve(edge_count);
    adjacency_.reserve(node_count);
}

void Graph::add_node(Node node) {
    if (node.has_coordinates
        && (!std::isfinite(node.latitude_deg) || !std::isfinite(node.longitude_deg)
            || node.latitude_deg < -90.0 || node.latitude_deg > 90.0
            || node.longitude_deg < -180.0 || node.longitude_deg > 180.0)) {
        throw std::invalid_argument("node coordinates must be finite and within bounds");
    }
    const NodeId node_id = node.id;
    if (!nodes_.emplace(node_id, std::move(node)).second) {
        throw std::invalid_argument("duplicate node id");
    }
    adjacency_.try_emplace(node_id);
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

    const Node& from = node(edge.from);
    const Node& to = node(edge.to);
    if (!from.has_coordinates || !to.has_coordinates) {
        heuristic_scale_ = 0.0;
    } else {
        const double straight_line_m = haversine_distance_m(from, to);
        if (straight_line_m > 0.0) {
            heuristic_scale_ = std::min(heuristic_scale_, edge.distance_m / straight_line_m);
        }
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
    return nodes_.contains(id);
}

bool Graph::contains_edge(EdgeId id) const {
    return edge_ids_.contains(id);
}

const Node& Graph::node(NodeId id) const {
    return nodes_.at(id);
}

const std::vector<Edge>& Graph::outgoing_edges(NodeId id) const {
    return adjacency_.at(id);
}

std::size_t Graph::node_count() const {
    return nodes_.size();
}

std::size_t Graph::edge_count() const {
    return edge_count_;
}

double Graph::heuristic_scale() const noexcept {
    return std::min(heuristic_scale_, 1.0);
}

}
