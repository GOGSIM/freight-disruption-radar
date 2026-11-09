#pragma once

#include <cstddef>
#include <optional>
#include <span>
#include <vector>

#include "freight_router/graph.hpp"
#include "freight_router/risk_field.hpp"
#include "freight_router/scenario_overlay.hpp"

namespace freight_router {

enum class RouteStatus {
    ok,
    invalid_source,
    invalid_target,
    unreachable,
};

struct RouteResult {
    RouteStatus status;
    std::vector<NodeId> nodes;
    std::vector<EdgeId> edges;
    std::optional<double> distance_m;
    std::optional<double> weighted_risk;
    std::optional<double> max_edge_risk;
    std::size_t expanded_nodes = 0;

    [[nodiscard]] bool found() const noexcept {
        return status == RouteStatus::ok;
    }
};

// Scenario-aware overloads share the original kernel and never copy/edit Graph.
[[nodiscard]] RouteResult dijkstra_shortest_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field, const ScenarioOverlay& scenario
);
[[nodiscard]] RouteResult astar_shortest_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field, const ScenarioOverlay& scenario
);
[[nodiscard]] RouteResult risk_aware_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field, const ScenarioOverlay& scenario, double risk_lambda
);

// One search to the cheapest reachable member of a physical endpoint's state set.
[[nodiscard]] RouteResult dijkstra_shortest_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field = RiskField{}
);
[[nodiscard]] RouteResult astar_shortest_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field = RiskField{}
);
[[nodiscard]] RouteResult risk_aware_path_to_any(
    const Graph& graph, NodeId source, std::span<const NodeId> targets,
    const RiskField& risk_field, double risk_lambda
);

[[nodiscard]] RouteResult dijkstra_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target
);

[[nodiscard]] RouteResult dijkstra_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    const RiskField& risk_field
);

[[nodiscard]] RouteResult astar_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target
);

[[nodiscard]] RouteResult astar_shortest_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    const RiskField& risk_field
);

[[nodiscard]] RouteResult risk_aware_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    double risk_lambda
);

[[nodiscard]] RouteResult risk_aware_path(
    const Graph& graph,
    NodeId source,
    NodeId target,
    const RiskField& risk_field,
    double risk_lambda
);

}
