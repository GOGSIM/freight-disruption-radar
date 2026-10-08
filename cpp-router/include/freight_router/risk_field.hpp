#pragma once

#include <cstddef>
#include <unordered_map>

#include "freight_router/graph.hpp"

namespace freight_router {

class RiskField {
public:
    RiskField() = default;
    explicit RiskField(std::unordered_map<EdgeId, float> overrides);

    [[nodiscard]] float risk_for(const Edge& edge) const noexcept;
    [[nodiscard]] std::size_t override_count() const noexcept;

private:
    std::unordered_map<EdgeId, float> overrides_;
};

}
