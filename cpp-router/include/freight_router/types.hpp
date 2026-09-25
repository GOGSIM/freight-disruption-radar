#pragma once

#include <cstdint>

namespace freight_router {

using NodeId = std::int64_t;

// EdgeId is the stable database identity of an edge. It must be copied from
// core.road_edges.id unchanged: the router must never renumber edges locally.
// This identity is what joins routes to risk and scenario overlays.
using EdgeId = std::int64_t;

static_assert(sizeof(NodeId) == 8);
static_assert(sizeof(EdgeId) == 8);

}  // namespace freight_router
