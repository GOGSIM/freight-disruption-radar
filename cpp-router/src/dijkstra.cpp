#include "freight_router/routing.hpp"

#include <algorithm>
#include <cmath>
#include <functional>
#include <limits>
#include <numbers>
#include <queue>
#include <stdexcept>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <utility>

namespace freight_router {
namespace {

enum class SearchAlgorithm {
    dijkstra,
    astar,
    risk_aware,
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
    std::span<const NodeId> targets,
    const RiskField& risk_field,
    SearchAlgorithm algorithm,
    double risk_lambda = 0.0,
    const ScenarioOverlay* scenario = nullptr
) {
    if (scenario != nullptr) scenario->validate_for(graph);
    if (!graph.contains_node(source)) {
        return {RouteStatus::invalid_source, {}, {}, std::nullopt, std::nullopt, std::nullopt, 0};
    }
    if (targets.empty() || std::any_of(targets.begin(), targets.end(), [&](NodeId target) {
        return !graph.contains_node(target);
    })) {
        return {RouteStatus::invalid_target, {}, {}, std::nullopt, std::nullopt, std::nullopt, 0};
    }
    const std::unordered_set<NodeId> target_set(targets.begin(), targets.end());
    if (target_set.contains(source)) {
        return {RouteStatus::ok, {source}, {}, 0.0, 0.0, 0.0, 1};
    }

    const auto heuristic = [&](NodeId node) {
        if (algorithm != SearchAlgorithm::astar) {
            return 0.0;
        }
        double distance = std::numeric_limits<double>::infinity();
        for (const auto target : targets) {
            distance = std::min(distance, haversine_distance_m(graph.node(node), graph.node(target)));
        }
        return graph.heuristic_scale() * distance;
    };

    using QueueEntry = std::tuple<double, double, NodeId>;
    std::priority_queue<QueueEntry, std::vector<QueueEntry>, std::greater<>> queue;
    std::unordered_map<NodeId, double> objective_costs;
    std::unordered_map<NodeId, NodeId> previous_nodes;
    std::unordered_map<NodeId, EdgeId> previous_edges;
    std::unordered_map<NodeId, double> previous_edge_distances;
    std::unordered_map<NodeId, float> previous_edge_risks;
    std::size_t expanded_nodes = 0;
    std::optional<NodeId> reached_target;

    objective_costs.emplace(source, 0.0);
    queue.emplace(heuristic(source), 0.0, source);

    while (!queue.empty()) {
        const auto [estimated_total, objective_cost, node] = queue.top();
        static_cast<void>(estimated_total);
        queue.pop();

        if (objective_cost != objective_costs.at(node)) {
            continue;
        }
        ++expanded_nodes;
        if (target_set.contains(node)) {
            reached_target = node;
            break;
        }

        for (const Edge& edge : graph.outgoing_edges(node)) {
            if (risk_field.is_blocked(edge.id)) {
                continue;
            }
            const float active_risk = risk_field.risk_for(edge);
            if (scenario != nullptr && scenario->is_blocked(edge.id)) {
                continue;
            }
            const float effective_risk = scenario == nullptr
                ? active_risk : scenario->risk_for(edge, risk_field);
            const double multiplier = algorithm == SearchAlgorithm::risk_aware
                ? 1.0 + risk_lambda * static_cast<double>(effective_risk)
                : 1.0;
            const double edge_cost = edge.distance_m * multiplier;
            const double candidate = objective_cost + edge_cost;
            if (!std::isfinite(edge_cost) || !std::isfinite(candidate)) {
                throw std::invalid_argument("route objective cost must remain finite");
            }
            const auto existing = objective_costs.find(edge.to);
            if (existing != objective_costs.end() && candidate >= existing->second) {
                continue;
            }

            objective_costs[edge.to] = candidate;
            previous_nodes[edge.to] = node;
            previous_edges[edge.to] = edge.id;
            previous_edge_distances[edge.to] = edge.distance_m;
            previous_edge_risks[edge.to] = effective_risk;
            queue.emplace(candidate + heuristic(edge.to), candidate, edge.to);
        }
    }

    if (!reached_target) {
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

    const NodeId target = *reached_target;
    std::vector<NodeId> nodes{target};
    std::vector<EdgeId> edges;
    double total_distance = 0.0;
    double maximum_edge_distance = 0.0;
    double max_edge_risk = 0.0;
    NodeId current = target;
    while (current != source) {
        edges.push_back(previous_edges.at(current));
        const double edge_distance = previous_edge_distances.at(current);
        const double edge_risk = previous_edge_risks.at(current);
        total_distance += edge_distance;
        if (!std::isfinite(total_distance)) {
            throw std::invalid_argument("route distance must remain finite");
        }
        maximum_edge_distance = std::max(maximum_edge_distance, edge_distance);
        max_edge_risk = std::max(max_edge_risk, edge_risk);
        current = previous_nodes.at(current);
        nodes.push_back(current);
    }

    std::reverse(nodes.begin(), nodes.end());
    std::reverse(edges.begin(), edges.end());
    // Scaling by the largest selected edge avoids distance*risk underflow for
    // subnormal distances without changing the weighted-mean definition.
    double scaled_distance_sum = 0.0;
    double scaled_risk_sum = 0.0;
    for (std::size_t index = 1; index < nodes.size(); ++index) {
        const auto node = nodes[index];
        const double weight = previous_edge_distances.at(node) / maximum_edge_distance;
        scaled_distance_sum += weight;
        scaled_risk_sum += weight * previous_edge_risks.at(node);
    }
    // The mathematical weighted mean cannot exceed the largest selected risk;
    // correct only the possible final division/summation roundoff, not inputs.
    const double weighted_risk = std::min(scaled_risk_sum / scaled_distance_sum, max_edge_risk);
    return {
        RouteStatus::ok,
        std::move(nodes),
        std::move(edges),
        total_distance,
        weighted_risk,
        max_edge_risk,
        expanded_nodes,
    };
}

}

RouteResult dijkstra_shortest_path(const Graph& graph, NodeId source, NodeId target) {
    return dijkstra_shortest_path(graph, source, target, RiskField{});
}

RouteResult dijkstra_shortest_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field, const ScenarioOverlay& scenario
) {
    return shortest_path(graph, source, targets, risk_field, SearchAlgorithm::dijkstra, 0.0, &scenario);
}

RouteResult astar_shortest_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field, const ScenarioOverlay& scenario
) {
    return shortest_path(graph, source, targets, risk_field, SearchAlgorithm::astar, 0.0, &scenario);
}

RouteResult risk_aware_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field, const ScenarioOverlay& scenario, double risk_lambda
) {
    if (!std::isfinite(risk_lambda) || risk_lambda < 0.0) {
        throw std::invalid_argument("risk lambda must be finite and non-negative");
    }
    return shortest_path(
        graph, source, targets, risk_field, SearchAlgorithm::risk_aware, risk_lambda, &scenario
    );
}

RouteResult dijkstra_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    const RiskField& risk_field
) {
    return dijkstra_shortest_path_to_any(graph, source, std::span{&target, 1}, risk_field);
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
    return astar_shortest_path_to_any(graph, source, std::span{&target, 1}, risk_field);
}

RouteResult risk_aware_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    double risk_lambda
) {
    return risk_aware_path(graph, source, target, RiskField{}, risk_lambda);
}

RouteResult risk_aware_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    const RiskField& risk_field,
    double risk_lambda
) {
    return risk_aware_path_to_any(graph, source, std::span{&target, 1}, risk_field, risk_lambda);
}

RouteResult dijkstra_shortest_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets, const RiskField& risk_field
) {
    return shortest_path(graph, source, targets, risk_field, SearchAlgorithm::dijkstra);
}

RouteResult astar_shortest_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets, const RiskField& risk_field
) {
    return shortest_path(graph, source, targets, risk_field, SearchAlgorithm::astar);
}

RouteResult risk_aware_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field, double risk_lambda
) {
    if (!std::isfinite(risk_lambda) || risk_lambda < 0.0) {
        throw std::invalid_argument("risk lambda must be finite and non-negative");
    }
    return shortest_path(
        graph,
        source,
        targets,
        risk_field,
        SearchAlgorithm::risk_aware,
        risk_lambda
    );
}

}
