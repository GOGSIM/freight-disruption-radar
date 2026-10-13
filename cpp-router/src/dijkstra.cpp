#include "freight_router/routing.hpp"

#include <algorithm>
#include <cmath>
#include <functional>
#include <numbers>
#include <queue>
#include <tuple>
#include <unordered_map>
#include <utility>

namespace freight_router {
namespace {

enum class SearchAlgorithm {
    dijkstra,
    astar,
};

double haversine_distance_m(const Node& from, const Node& to) {
    if (!from.has_coordinates || !to.has_coordinates) {
        return 0.0;
    }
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

RouteResult shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    const RiskField& risk_field,
    SearchAlgorithm algorithm
) {
    if (!graph.contains_node(source)) {
        return {RouteStatus::invalid_source, {}, {}, std::nullopt, std::nullopt, std::nullopt, 0};
    }
    if (!graph.contains_node(target)) {
        return {RouteStatus::invalid_target, {}, {}, std::nullopt, std::nullopt, std::nullopt, 0};
    }
    if (source == target) {
        return {RouteStatus::ok, {source}, {}, 0.0, 0.0, 0.0, 1};
    }

    const auto heuristic = [&](NodeId node) {
        if (algorithm == SearchAlgorithm::dijkstra) {
            return 0.0;
        }
        return graph.heuristic_scale()
            * haversine_distance_m(graph.node(node), graph.node(target));
    };

    using QueueEntry = std::tuple<double, double, NodeId>;
    std::priority_queue<QueueEntry, std::vector<QueueEntry>, std::greater<>> queue;
    std::unordered_map<NodeId, double> distances;
    std::unordered_map<NodeId, NodeId> previous_nodes;
    std::unordered_map<NodeId, EdgeId> previous_edges;
    std::unordered_map<NodeId, double> previous_edge_distances;
    std::unordered_map<NodeId, float> previous_edge_risks;
    std::size_t expanded_nodes = 0;

    distances.emplace(source, 0.0);
    queue.emplace(heuristic(source), 0.0, source);

    while (!queue.empty()) {
        const auto [estimated_total, distance, node] = queue.top();
        static_cast<void>(estimated_total);
        queue.pop();

        if (distance != distances.at(node)) {
            continue;
        }
        ++expanded_nodes;
        if (node == target) {
            break;
        }

        for (const Edge& edge : graph.outgoing_edges(node)) {
            const double candidate = distance + edge.distance_m;
            const auto existing = distances.find(edge.to);
            if (existing != distances.end() && candidate >= existing->second) {
                continue;
            }

            distances[edge.to] = candidate;
            previous_nodes[edge.to] = node;
            previous_edges[edge.to] = edge.id;
            previous_edge_distances[edge.to] = edge.distance_m;
            previous_edge_risks[edge.to] = risk_field.risk_for(edge);
            queue.emplace(candidate + heuristic(edge.to), candidate, edge.to);
        }
    }

    const auto target_distance = distances.find(target);
    if (target_distance == distances.end()) {
        return {
            RouteStatus::unreachable,
            {},
            {},
            std::nullopt,
            std::nullopt,
            std::nullopt,
            expanded_nodes,
        };
    }

    std::vector<NodeId> nodes{target};
    std::vector<EdgeId> edges;
    double risk_distance_sum = 0.0;
    double max_edge_risk = 0.0;
    NodeId current = target;
    while (current != source) {
        edges.push_back(previous_edges.at(current));
        const double edge_risk = previous_edge_risks.at(current);
        risk_distance_sum += previous_edge_distances.at(current) * edge_risk;
        max_edge_risk = std::max(max_edge_risk, edge_risk);
        current = previous_nodes.at(current);
        nodes.push_back(current);
    }

    std::reverse(nodes.begin(), nodes.end());
    std::reverse(edges.begin(), edges.end());
    return {
        RouteStatus::ok,
        std::move(nodes),
        std::move(edges),
        target_distance->second,
        risk_distance_sum / target_distance->second,
        max_edge_risk,
        expanded_nodes,
    };
}

}

RouteResult dijkstra_shortest_path(const Graph& graph, NodeId source, NodeId target) {
    return dijkstra_shortest_path(graph, source, target, RiskField{});
}

RouteResult dijkstra_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    const RiskField& risk_field
) {
    return shortest_path(graph, source, target, risk_field, SearchAlgorithm::dijkstra);
}

RouteResult astar_shortest_path(const Graph& graph, NodeId source, NodeId target) {
    return astar_shortest_path(graph, source, target, RiskField{});
}

RouteResult astar_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    const RiskField& risk_field
) {
    return shortest_path(graph, source, target, risk_field, SearchAlgorithm::astar);
}

}
