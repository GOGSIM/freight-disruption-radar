#include <algorithm>
#include <chrono>
#include <cstddef>
#include <iostream>
#include <string_view>
#include <vector>

#include "freight_router/routing.hpp"

namespace {

freight_router::Graph make_corridor_with_decoys(
    std::size_t corridor_length,
    std::size_t branch_depth
) {
    freight_router::Graph graph;
    graph.reserve(
        corridor_length * (branch_depth + 1),
        (corridor_length - 1) + corridor_length * branch_depth
    );
    for (std::size_t column = 0; column < corridor_length; ++column) {
        graph.add_node({
            static_cast<freight_router::NodeId>(column),
            29.0,
            -96.0 + static_cast<double>(column) * 0.001,
            true,
        });
    }
    freight_router::EdgeId edge_id = 1;
    for (std::size_t column = 0; column + 1 < corridor_length; ++column) {
        graph.add_edge({
            edge_id++,
            static_cast<freight_router::NodeId>(column),
            static_cast<freight_router::NodeId>(column + 1),
            100.0,
            0.1F,
        });
    }
    freight_router::NodeId next_node = static_cast<freight_router::NodeId>(corridor_length);
    for (std::size_t column = 0; column < corridor_length; ++column) {
        freight_router::NodeId previous = static_cast<freight_router::NodeId>(column);
        for (std::size_t depth = 1; depth <= branch_depth; ++depth) {
            const freight_router::NodeId current = next_node++;
            graph.add_node({
                current,
                29.0 + static_cast<double>(depth) * 0.001,
                -96.0 + static_cast<double>(column) * 0.001,
                true,
            });
            graph.add_edge({edge_id++, previous, current, 115.0, 0.1F});
            previous = current;
        }
    }
    return graph;
}

struct Sample {
    double microseconds;
    std::size_t expanded_nodes;
};

template <typename Search>
std::vector<Sample> measure(
    const freight_router::Graph& graph,
    freight_router::NodeId target,
    Search search
) {
    std::vector<Sample> samples;
    samples.reserve(100);
    for (std::size_t iteration = 0; iteration < 100; ++iteration) {
        const auto start = std::chrono::steady_clock::now();
        const auto route = search(
            graph,
            0,
            target
        );
        const auto elapsed = std::chrono::steady_clock::now() - start;
        samples.push_back({
            std::chrono::duration<double, std::micro>(elapsed).count(),
            route.expanded_nodes,
        });
    }
    return samples;
}

void print_summary(std::string_view name, std::vector<Sample> samples) {
    std::sort(samples.begin(), samples.end(), [](const Sample& left, const Sample& right) {
        return left.microseconds < right.microseconds;
    });
    const std::size_t median = samples.size() / 2;
    const std::size_t p95 = (samples.size() * 95 - 1) / 100;
    std::cout << name << ": median_us=" << samples[median].microseconds
              << " p95_us=" << samples[p95].microseconds
              << " expanded_nodes=" << samples[median].expanded_nodes << '\n';
}

}

int main() {
    constexpr std::size_t corridor_length = 80;
    constexpr std::size_t branch_depth = 20;
    const auto graph = make_corridor_with_decoys(corridor_length, branch_depth);
    const auto target = static_cast<freight_router::NodeId>(corridor_length - 1);
    print_summary("dijkstra", measure(graph, target, [](const auto& value, auto source, auto target) {
        return freight_router::dijkstra_shortest_path(value, source, target);
    }));
    print_summary("astar", measure(graph, target, [](const auto& value, auto source, auto target) {
        return freight_router::astar_shortest_path(value, source, target);
    }));
    return 0;
}
