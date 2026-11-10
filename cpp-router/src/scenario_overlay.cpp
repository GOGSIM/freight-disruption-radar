#include "freight_router/scenario_overlay.hpp"

#include <stdexcept>
#include <utility>

namespace freight_router {

ScenarioOverlay::ScenarioOverlay(
    const Graph& graph,
    std::unordered_map<EdgeId, float> risk_overrides,
    std::unordered_set<EdgeId> blocked
) : graph_(&graph), risks_(risk_overrides), blocked_(std::move(blocked)) {
    for (const auto& [id, risk] : risk_overrides) {
        static_cast<void>(risk);
        if (!graph.contains_edge(id)) {
            throw std::invalid_argument("scenario contains an unknown risk edge ID");
        }
    }
    for (const auto id : blocked_) {
        if (!graph.contains_edge(id)) {
            throw std::invalid_argument("scenario contains an unknown blocked edge ID");
        }
    }
}

bool ScenarioOverlay::is_blocked(EdgeId id) const noexcept {
    return blocked_.contains(id);
}

void ScenarioOverlay::validate_for(const Graph& graph) const {
    if (graph_ != &graph) {
        throw std::invalid_argument("scenario belongs to another graph instance");
    }
}

float ScenarioOverlay::risk_for(const Edge& edge, const RiskField& model) const noexcept {
    Edge inherited = edge;
    inherited.base_risk = model.risk_for(edge);
    return risks_.risk_for(inherited);
}

}
