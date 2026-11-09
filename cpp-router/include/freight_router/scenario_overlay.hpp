#pragma once

#include <unordered_map>
#include <unordered_set>

#include "freight_router/risk_field.hpp"

namespace freight_router {

// Owned, read-only request data. No graph or prediction is edited by a scenario.
class ScenarioOverlay {
public:
    explicit ScenarioOverlay(
        const Graph& graph,
        std::unordered_map<EdgeId, float> risk_overrides = {},
        std::unordered_set<EdgeId> blocked = {}
    );

    [[nodiscard]] bool is_blocked(EdgeId id) const noexcept;
    [[nodiscard]] float risk_for(const Edge& edge, const RiskField& model) const noexcept;
    void validate_for(const Graph& graph) const;

private:
    const Graph* graph_;
    RiskField risks_;
    std::unordered_set<EdgeId> blocked_;
};

}
