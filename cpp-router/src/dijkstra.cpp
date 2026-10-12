#include "freight_router/routing.hpp"

#include <algorithm>
#include <functional>
#include <queue>
#include <unordered_map>
#include <utility>

namespace freight_router {

RouteResult dijkstra_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target
) {
    if (!graph.contains_node(source)) {
        return {RouteStatus::invalid_source, {}, {}, std::nullopt};
    }
    if (!graph.contains_node(target)) {
        return {RouteStatus::invalid_target, {}, {}, std::nullopt};
    }
    if (source == target) {
        return {RouteStatus::ok, {source}, {}, 0.0};
    }

    using QueueEntry = std::pair<double, NodeId>;
    std::priority_queue<QueueEntry, std::vector<QueueEntry>, std::greater<>> queue;
    std::unordered_map<NodeId, double> distances;
    std::unordered_map<NodeId, NodeId> previous_nodes;
    std::unordered_map<NodeId, EdgeId> previous_edges;

    distances.emplace(source, 0.0);
    queue.emplace(0.0, source);

    while (!queue.empty()) {
        const auto [distance, node] = queue.top();
        queue.pop();

        if (distance != distances.at(node)) {
            continue;
        }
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
            queue.emplace(candidate, edge.to);
        }
    }

    const auto target_distance = distances.find(target);
    if (target_distance == distances.end()) {
        return {RouteStatus::unreachable, {}, {}, std::nullopt};
    }

    std::vector<NodeId> nodes{target};
    std::vector<EdgeId> edges;
    NodeId current = target;
    while (current != source) {
        edges.push_back(previous_edges.at(current));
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
    };
}

}
