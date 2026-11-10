#pragma once

#include <cstddef>
#include <unordered_map>
#include <unordered_set>

#include "freight_router/graph.hpp"

namespace freight_router {

class RiskField {
public:
    RiskField() = default;
    explicit RiskField(std::unordered_map<EdgeId, float> overrides);
    RiskField(std::unordered_map<EdgeId, float> overrides, std::unordered_set<EdgeId> blocked);

    [[nodiscard]] float risk_for(const Edge& edge) const noexcept;
    [[nodiscard]] bool is_blocked(EdgeId edge_id) const noexcept;
    [[nodiscard]] std::size_t override_count() const noexcept;

private:
    std::unordered_map<EdgeId, float> overrides_;
    std::unordered_set<EdgeId> blocked_;
};

}
