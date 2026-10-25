#include <algorithm>
#include <charconv>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "freight_router/routing.hpp"

namespace {
struct Config {
    std::size_t corridor = 80;
    std::size_t branches = 20;
    std::size_t iterations = 100;
    std::size_t warmup = 5;
    double risk_lambda = 2.0;
};

template <typename T> T number(std::string_view text) {
    T result{};
    const auto parsed = std::from_chars(text.data(), text.data() + text.size(), result);
    if (parsed.ec != std::errc{} || parsed.ptr != text.data() + text.size()) {
        throw std::invalid_argument("option requires a complete numeric value");
    }
    return result;
}

Config parse(int argc, char** argv) {
    Config config;
    for (int index = 1; index < argc; ++index) {
        const std::string_view option{argv[index]};
        if (++index == argc) throw std::invalid_argument("option requires a value");
        const std::string_view value{argv[index]};
        if (option == "--corridor") config.corridor = number<std::size_t>(value);
        else if (option == "--branches") config.branches = number<std::size_t>(value);
        else if (option == "--iterations") config.iterations = number<std::size_t>(value);
        else if (option == "--warmup") config.warmup = number<std::size_t>(value);
        else if (option == "--risk-lambda") config.risk_lambda = number<double>(value);
        else throw std::invalid_argument("unknown benchmark option: " + std::string{option});
    }
    if (config.corridor < 3 || config.corridor > 10000 || config.branches > 1000
        || config.corridor * (config.branches + 2) > 1000000
        || config.iterations == 0 || config.iterations > 10000 || config.warmup > 10000
        || !std::isfinite(config.risk_lambda) || config.risk_lambda < 0.0) {
        throw std::invalid_argument("invalid or excessive benchmark dimensions/iterations/lambda");
    }
    return config;
}

struct Fixture {
    freight_router::Graph graph;
    freight_router::RiskField overlay;
};

Fixture make_fixture(const Config& config) {
    freight_router::Graph graph;
    const auto columns = config.corridor;
    graph.reserve(columns * (config.branches + 2), 2 * (columns - 1) + 2 + columns * config.branches);
    for (std::size_t row = 0; row < 2; ++row) {
        for (std::size_t column = 0; column < columns; ++column) {
            graph.add_node({static_cast<freight_router::NodeId>(row * columns + column),
                29.0 - static_cast<double>(row) * 0.002,
                -96.0 + static_cast<double>(column) * 0.001, true});
        }
    }
    freight_router::EdgeId edge_id = 1;
    std::unordered_map<freight_router::EdgeId, float> probabilities;
    for (std::size_t column = 0; column + 1 < columns; ++column) {
        probabilities.emplace(edge_id, 0.9F);
        graph.add_edge({edge_id++, static_cast<freight_router::NodeId>(column),
            static_cast<freight_router::NodeId>(column + 1), 100.0, 0.1F});
        graph.add_edge({edge_id++, static_cast<freight_router::NodeId>(columns + column),
            static_cast<freight_router::NodeId>(columns + column + 1), 105.0, 0.05F});
    }
    graph.add_edge({edge_id++, 0, static_cast<freight_router::NodeId>(columns), 300.0, 0.05F});
    graph.add_edge({edge_id++, static_cast<freight_router::NodeId>(2 * columns - 1),
        static_cast<freight_router::NodeId>(columns - 1), 300.0, 0.05F});
    auto next_node = static_cast<freight_router::NodeId>(2 * columns);
    for (std::size_t column = 0; column < columns; ++column) {
        auto previous = static_cast<freight_router::NodeId>(column);
        for (std::size_t depth = 1; depth <= config.branches; ++depth) {
            const auto current = next_node++;
            graph.add_node({current, 29.0 + static_cast<double>(depth) * 0.001,
                -96.0 + static_cast<double>(column) * 0.001, true});
            graph.add_edge({edge_id++, previous, current, 115.0, 0.1F});
            previous = current;
        }
    }
    return {std::move(graph), freight_router::RiskField{std::move(probabilities)}};
}

bool close(double left, double right) {
    return std::isfinite(left) && std::isfinite(right)
        && std::abs(left - right) <= 1e-9 * std::max({1.0, std::abs(left), std::abs(right)});
}

void verify(const freight_router::Graph& graph, const freight_router::RiskField& overlay,
            const freight_router::RouteResult& result, freight_router::NodeId target) {
    if (!result.found() || result.nodes.size() != result.edges.size() + 1
        || result.nodes.front() != 0 || result.nodes.back() != target
        || !result.distance_m || !result.weighted_risk || !result.max_edge_risk) {
        throw std::runtime_error("benchmark routing result has an invalid shape");
    }
    double distance = 0.0, risk_distance = 0.0, max_risk = 0.0;
    for (std::size_t index = 0; index < result.edges.size(); ++index) {
        const auto& outgoing = graph.outgoing_edges(result.nodes[index]);
        const auto edge = std::find_if(outgoing.begin(), outgoing.end(), [&](const auto& candidate) {
            return candidate.id == result.edges[index] && candidate.to == result.nodes[index + 1];
        });
        if (edge == outgoing.end()) throw std::runtime_error("benchmark route is not a directed path");
        distance += edge->distance_m;
        const double risk = overlay.risk_for(*edge);
        risk_distance += edge->distance_m * risk;
        max_risk = std::max(max_risk, risk);
    }
    if (!std::isfinite(*result.distance_m) || !std::isfinite(*result.weighted_risk)
        || !std::isfinite(*result.max_edge_risk) || !close(*result.distance_m, distance)
        || !close(*result.weighted_risk, risk_distance / distance)
        || !close(*result.max_edge_risk, max_risk)) {
        throw std::runtime_error("benchmark route metrics disagree with its selected edges");
    }
}

void same_result(const freight_router::RouteResult& left, const freight_router::RouteResult& right) {
    if (left.status != right.status || left.nodes != right.nodes || left.edges != right.edges
        || left.distance_m != right.distance_m || left.weighted_risk != right.weighted_risk
        || left.max_edge_risk != right.max_edge_risk) {
        throw std::runtime_error("benchmark route changed on an immutable input");
    }
}

template <typename Search>
void measure(std::string_view name, const Config& config, const freight_router::RouteResult& expected,
             Search search) {
    for (std::size_t iteration = 0; iteration < config.warmup; ++iteration) same_result(search(), expected);
    std::vector<double> durations;
    durations.reserve(config.iterations);
    for (std::size_t iteration = 0; iteration < config.iterations; ++iteration) {
        const auto start = std::chrono::steady_clock::now();
        const auto result = search();
        const auto elapsed = std::chrono::steady_clock::now() - start;
        durations.push_back(std::chrono::duration<double, std::micro>(elapsed).count());
        same_result(result, expected); // correctness checks are outside the timed interval
    }
    std::sort(durations.begin(), durations.end());
    const auto middle = durations.size() / 2;
    const double median = durations.size() % 2 != 0 ? durations[middle]
        : durations[middle - 1] + (durations[middle] - durations[middle - 1]) / 2.0;
    const auto p95 = (durations.size() * 95 + 99) / 100 - 1;
    std::cout << name << ',' << median << ',' << durations[p95]
              << ',' << expected.expanded_nodes << ',' << *expected.distance_m
              << ',' << *expected.weighted_risk << ',' << *expected.max_edge_risk << '\n';
}
}

int main(int argc, char** argv) {
    if (argc == 2 && std::string_view{argv[1]} == "--help") {
        std::cout << "Options: --corridor 80 --branches 20 --iterations 100 --warmup 5 --risk-lambda 2\n"
                     "Synthetic two-corridor graph with directed dead-end branches; no wall-time pass threshold.\n";
        return 0;
    }
    try {
        const auto config = parse(argc, argv);
        const auto fixture = make_fixture(config);
        const auto& graph = fixture.graph;
        const auto& overlay = fixture.overlay;
        const auto target = static_cast<freight_router::NodeId>(config.corridor - 1);
        const auto dijkstra = freight_router::dijkstra_shortest_path(graph, 0, target, overlay);
        const auto astar = freight_router::astar_shortest_path(graph, 0, target, overlay);
        const auto safest = freight_router::risk_aware_path(graph, 0, target, overlay, config.risk_lambda);
        for (const auto* result : {&dijkstra, &astar, &safest}) verify(graph, overlay, *result, target);
        same_result(dijkstra, astar);
        same_result(dijkstra, freight_router::risk_aware_path(graph, 0, target, overlay, 0.0));
        const double top_distance = static_cast<double>(config.corridor - 1) * 100.0;
        const double low_distance = static_cast<double>(config.corridor - 1) * 105.0 + 600.0;
        const double optimum = std::min(top_distance * (1.0 + config.risk_lambda * 0.9F),
            low_distance * (1.0 + config.risk_lambda * 0.05F));
        if (!close(*dijkstra.distance_m, top_distance)
            || !close(*safest.distance_m * (1.0 + config.risk_lambda * *safest.weighted_risk), optimum)) {
            throw std::runtime_error("benchmark disagrees with the two-corridor analytical optimum");
        }
        std::cout << std::setprecision(10)
            << "format=freight-router-benchmark-v1 dataset=synthetic-two-corridors-v1"
            << " nodes=" << graph.node_count() << " edges=" << graph.edge_count()
            << " overlay_edges=" << overlay.override_count() << " source=0 target=" << target
            << " iterations=" << config.iterations << " warmup=" << config.warmup
            << " lambda=" << config.risk_lambda << " build="
#ifdef NDEBUG
            << "release"
#else
            << "debug"
#endif
            << " compiler="
#if defined(__clang__)
            << "clang-" << __clang_version__
#elif defined(__GNUC__)
            << "gcc-" << __VERSION__
#elif defined(_MSC_VER)
            << "msvc-" << _MSC_VER
#else
            << "unknown"
#endif
            << "\nalgorithm,median_us,p95_us,expanded_nodes,distance_m,weighted_risk,max_edge_risk\n";
        measure("dijkstra", config, dijkstra, [&] { return freight_router::dijkstra_shortest_path(graph, 0, target, overlay); });
        measure("astar", config, astar, [&] { return freight_router::astar_shortest_path(graph, 0, target, overlay); });
        measure("risk_aware", config, safest, [&] { return freight_router::risk_aware_path(graph, 0, target, overlay, config.risk_lambda); });
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "benchmark error: " << error.what() << '\n';
        return 2;
    }
}
