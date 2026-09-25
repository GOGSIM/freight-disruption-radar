#pragma once

#include <cstdint>

namespace freight_router {

using NodeId = std::int64_t;
using EdgeId = std::int64_t;

static_assert(sizeof(NodeId) == 8);
static_assert(sizeof(EdgeId) == 8);

}
