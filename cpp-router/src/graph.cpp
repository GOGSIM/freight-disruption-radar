#include "freight_router/graph.hpp"

namespace freight_router {

void Graph::add_edge(Edge edge) {
    edges_.push_back(edge);
}

std::size_t Graph::edge_count() const {
    return edges_.size();
}

}  // namespace freight_router

