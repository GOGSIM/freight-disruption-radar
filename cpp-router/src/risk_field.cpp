#include "freight_router/risk_field.hpp"

#include <cmath>
#include <stdexcept>
#include <utility>

namespace freight_router {

RiskField::RiskField(std::unordered_map<EdgeId, float> overrides)
    : overrides_(std::move(overrides)) {
    for (const auto& [edge_id, risk] : overrides_) {
        static_cast<void>(edge_id);
        if (!std::isfinite(risk) || risk < 0.0F || risk > 1.0F) {
            throw std::invalid_argument("risk override must be finite and within zero and one");
        }
    }
}

float RiskField::risk_for(const Edge& edge) const noexcept {
    const auto override = overrides_.find(edge.id);
    return override == overrides_.end() ? edge.base_risk : override->second;
}

std::size_t RiskField::override_count() const noexcept {
    return overrides_.size();
}

}
