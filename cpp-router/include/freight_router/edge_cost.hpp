#pragma once

#include <cmath>
#include <stdexcept>

namespace freight_router {
// Shared by search and diagnostics: distance remains a separate physical metric.
inline double edge_objective_cost(double distance_m, float risk, double lambda) {
    const double cost = distance_m * (1.0 + lambda * static_cast<double>(risk));
    if (!std::isfinite(cost)) throw std::invalid_argument("route objective cost must remain finite");
    return cost;
}
}
