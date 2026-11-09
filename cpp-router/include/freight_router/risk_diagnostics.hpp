#pragma once

#include "freight_router/routing.hpp"

namespace freight_router {
struct RiskSegment {
    std::size_t ordinal;
    EdgeId edge_id;
    NodeId from, to;
    double distance_m;
    float base_risk;
    std::optional<float> model_risk, manual_risk;
    float effective_risk;
    double objective_cost;
};
struct RouteDiagnostics {
    RouteResult route;
    std::vector<RiskSegment> segments;
    std::optional<double> objective_cost;
};
struct DiagnosticComparison {
    RouteDiagnostics baseline_shortest, baseline_safest, scenario_shortest, scenario_safest;
};
[[nodiscard]] DiagnosticComparison compare_diagnostics(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const std::unordered_map<EdgeId, float>& model,
    const std::unordered_map<EdgeId, float>& manual,
    const std::unordered_set<EdgeId>& blocked, double lambda
);
}
