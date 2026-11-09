#include "freight_router/risk_diagnostics.hpp"
#include "freight_router/edge_cost.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace freight_router {
namespace {
RouteDiagnostics trace(
    const Graph& graph, RouteResult route,
    const std::unordered_map<EdgeId, float>& model,
    const std::unordered_map<EdgeId, float>& manual, double lambda
) {
    RouteDiagnostics result{std::move(route), {}, std::nullopt};
    if (!result.route.found()) return result;
    result.objective_cost = 0.0;
    const auto& path = result.route;
    for (std::size_t i = 0; i < path.edges.size(); ++i) {
        const auto& outgoing = graph.outgoing_edges(path.nodes.at(i));
        const auto edge = std::find_if(outgoing.begin(), outgoing.end(), [&](const Edge& e) {
            return e.id == path.edges[i] && e.to == path.nodes.at(i + 1);
        });
        if (edge == outgoing.end()) throw std::logic_error("route edge does not match graph");
        const auto m = model.find(edge->id), s = manual.find(edge->id);
        const std::optional<float> mr = m == model.end() ? std::nullopt : std::optional{m->second};
        const std::optional<float> sr = s == manual.end() ? std::nullopt : std::optional{s->second};
        const float effective = sr.value_or(mr.value_or(edge->base_risk));
        const double cost = edge_objective_cost(edge->distance_m, effective, lambda);
        *result.objective_cost += cost;
        if (!std::isfinite(*result.objective_cost)) {
            throw std::invalid_argument("route objective cost must remain finite");
        }
        result.segments.push_back({i, edge->id, edge->from, edge->to, edge->distance_m,
            edge->base_risk, mr, sr, effective, cost});
    }
    return result;
}
}

DiagnosticComparison compare_diagnostics(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const std::unordered_map<EdgeId, float>& model,
    const std::unordered_map<EdgeId, float>& manual,
    const std::unordered_set<EdgeId>& blocked, double lambda
) {
    if (!std::isfinite(lambda) || lambda < 0) throw std::invalid_argument("invalid risk lambda");
    // Constructors validate probabilities; validate IDs before any early return.
    const RiskField field{model};
    for (const auto& [id, risk] : model) {
        static_cast<void>(risk);
        if (!graph.contains_edge(id)) throw std::invalid_argument("unknown model edge ID");
    }
    const ScenarioOverlay scenario{graph, manual, blocked};
    return {
        trace(graph, dijkstra_shortest_path_to_any(graph, source, targets, field), model, {}, 0),
        trace(graph, risk_aware_path_to_any(graph, source, targets, field, lambda), model, {}, lambda),
        trace(graph, dijkstra_shortest_path_to_any(graph, source, targets, field, scenario), model, manual, 0),
        trace(graph, risk_aware_path_to_any(graph, source, targets, field, scenario, lambda), model, manual, lambda)
    };
}
}
