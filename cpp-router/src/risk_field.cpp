#include "freight_router/risk_field.hpp"

#include <cmath>
#include <stdexcept>
#include <utility>

namespace freight_router {

RiskField::RiskField(std::unordered_map<EdgeId, float> overrides)
    : RiskField(std::move(overrides), {}) {}

RiskField::RiskField(
    std::unordered_map<EdgeId, float> overrides, std::unordered_set<EdgeId> blocked
) : overrides_(std::move(overrides)), blocked_(std::move(blocked)) {
    for (const auto& [edge_id, risk] : overrides_) {
        static_cast<void>(edge_id);
        if (!std::isfinite(risk) || risk < 0.0F || risk > 1.0F) {
            throw std::invalid_argument("risk override must be finite and within zero and one");
        }
    }
}

bool RiskField::is_blocked(EdgeId edge_id) const noexcept {
    return blocked_.contains(edge_id);
}

float RiskField::risk_for(const Edge& edge) const noexcept {
    const auto override = overrides_.find(edge.id);
    return override == overrides_.end() ? edge.base_risk : override->second;
}

std::size_t RiskField::override_count() const noexcept {
    return overrides_.size();
}

}
