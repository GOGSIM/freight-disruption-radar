#include <cassert>

#include "freight_router/graph.hpp"

int main() {
    freight_router::Graph graph;
    graph.add_edge({101, 1, 2, 1000.0, 0.1F});
    graph.add_edge({103, 2, 3, 1000.0, 0.81F});

    assert(graph.edge_count() == 2);
    return 0;
}

