#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <random>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include "freight_router/routing.hpp"

namespace {
using namespace freight_router;
constexpr double infinity = std::numeric_limits<double>::infinity();
struct Fixture {
    Graph graph{GraphMetadata{"week14-oracle", "v1", 14}};
    std::vector<NodeId> nodes{std::numeric_limits<NodeId>::min(), -1, 0, 7, 11, 99,
                              std::numeric_limits<NodeId>::max()};
    std::vector<Edge> edges;
    explicit Fixture(unsigned seed) {
        std::mt19937 random(seed);
        for (std::size_t i = 0; i < nodes.size(); ++i) {
            const bool geographic = seed % 3 != 0;
            const double latitude = seed % 3 == 1 ? 29.75 : 29.75 + static_cast<double>(i) * .002;
            const double longitude = seed % 3 == 1 ? -95.4 : (i % 2 == 0 ? 179.99 : -179.995);
            graph.add_node({nodes[i], latitude, longitude, geographic && i != 4});
        }
        // Equal physical optima, a parallel edge, extreme signed EdgeIds, and an isolated node.
        add(0, 1, 10, .9F); add(1, 2, 10, .8F);
        add(0, 3, 10, .1F); add(3, 2, 10, .2F); add(0, 1, 12, .0F);
        for (std::size_t from = 0; from < 6; ++from) {
            for (std::size_t to = 0; to < 6; ++to) {
                // Explicit integer mapping keeps fixtures stable across standard libraries.
                if (from != to && random() % 4 == 0) {
                    // Sequence draws explicitly: argument evaluation order differs by compiler.
                    const double length = 1.0 + random() % 500;
                    const float risk = static_cast<float>(random() % 11) / 10;
                    add(from, to, length, risk);
                }
            }
        }
    }
    void add(std::size_t from, std::size_t to, double length, float risk) {
        constexpr std::array<EdgeId, 4> special{
            std::numeric_limits<EdgeId>::min(), std::numeric_limits<EdgeId>::max(), 0, -1};
        const EdgeId id = edges.size() < special.size() ? special[edges.size()]
            : static_cast<EdgeId>(edges.size()) + 100;
        edges.push_back({id, nodes[from], nodes[to], length, risk});
        graph.add_edge(edges.back());
    }
};
struct Edits {
    std::unordered_map<EdgeId, float> model, manual;
    std::unordered_set<EdgeId> blocked;
    Edits(const Fixture& fixture, unsigned variant) {
        for (std::size_t i = 0; i < fixture.edges.size(); ++i) {
            if (i % 3 == 0) model.emplace(fixture.edges[i].id, .75F);
        }
        if (variant != 0) {
            manual.emplace(fixture.edges[0].id, .0F);
            manual.emplace(fixture.edges[1].id, .0F);
            blocked.insert(fixture.edges[0].id); // blocked wins over explicit zero
        }
        if (variant == 2) {
            for (const auto& edge : fixture.edges) {
                if (edge.from == fixture.nodes[0]) blocked.insert(edge.id);
            }
        }
    }
    double risk(const Edge& edge) const {
        // Independent policy oracle: do not call production RiskField/ScenarioOverlay helpers.
        if (manual.contains(edge.id)) return manual.at(edge.id);
        if (model.contains(edge.id)) return model.at(edge.id);
        return edge.base_risk;
    }
};
std::vector<std::vector<double>> oracle(const Fixture& f, const Edits& edits, double lambda) {
    const auto n = f.nodes.size();
    std::vector<std::vector<double>> distance(n, std::vector<double>(n, infinity));
    for (std::size_t i = 0; i < n; ++i) distance[i][i] = 0;
    for (const auto& edge : f.edges) {
        if (edits.blocked.contains(edge.id)) continue;
        const auto from = static_cast<std::size_t>(std::find(f.nodes.begin(), f.nodes.end(), edge.from) - f.nodes.begin());
        const auto to = static_cast<std::size_t>(std::find(f.nodes.begin(), f.nodes.end(), edge.to) - f.nodes.begin());
        distance[from][to] = std::min(distance[from][to], edge.distance_m * (1 + lambda * edits.risk(edge)));
    }
    // Floyd-Warshall shares no search/reconstruction implementation with the router.
    for (std::size_t k = 0; k < n; ++k)
        for (std::size_t i = 0; i < n; ++i)
            for (std::size_t j = 0; j < n; ++j)
                distance[i][j] = std::min(distance[i][j], distance[i][k] + distance[k][j]);
    return distance;
}
void verify(const Fixture& f, const Edits& edits, NodeId source,
            const std::vector<NodeId>& targets, const RouteResult& route,
            double optimum, double lambda) {
    if (!std::isfinite(optimum)) {
        REQUIRE(route.status == RouteStatus::unreachable);
        REQUIRE(route.edges.empty()); REQUIRE(route.nodes.empty());
        REQUIRE_FALSE(route.distance_m); REQUIRE_FALSE(route.weighted_risk); REQUIRE_FALSE(route.max_edge_risk);
        return;
    }
    REQUIRE(route.found()); REQUIRE(route.distance_m); REQUIRE(route.weighted_risk); REQUIRE(route.max_edge_risk);
    REQUIRE(route.nodes.size() == route.edges.size() + 1);
    REQUIRE(route.nodes.front() == source);
    REQUIRE(std::find(targets.begin(), targets.end(), route.nodes.back()) != targets.end());
    double physical = 0, objective = 0, weighted = 0, maximum = 0;
    for (std::size_t i = 0; i < route.edges.size(); ++i) {
        const auto found = std::find_if(f.edges.begin(), f.edges.end(), [&](const Edge& e) { return e.id == route.edges[i]; });
        REQUIRE(found != f.edges.end());
        REQUIRE_FALSE(edits.blocked.contains(found->id));
        REQUIRE(found->from == route.nodes[i]); REQUIRE(found->to == route.nodes[i + 1]);
        const double risk = edits.risk(*found);
        physical += found->distance_m;
        objective += found->distance_m * (1 + lambda * risk);
        weighted += found->distance_m * risk;
        maximum = std::max(maximum, risk);
    }
    REQUIRE(objective == Catch::Approx(optimum).epsilon(1e-9).margin(1e-6));
    REQUIRE(*route.distance_m == Catch::Approx(physical).epsilon(1e-9).margin(1e-6));
    REQUIRE(*route.weighted_risk == Catch::Approx(physical ? weighted / physical : 0).margin(1e-7));
    REQUIRE(*route.max_edge_risk == Catch::Approx(maximum).margin(1e-7));
}
void exercise(bool risk_aware) {
    for (unsigned seed = 0; seed < 24; ++seed) {
        const Fixture f{0x14A57AU + seed};
        for (unsigned variant = 0; variant < 3; ++variant) {
            const Edits edits{f, variant};
            const RiskField model{edits.model};
            const ScenarioOverlay scenario{f.graph, edits.manual, edits.blocked};
            for (const double lambda : risk_aware ? std::vector<double>{0, 2.5} : std::vector<double>{0}) {
                const auto distances = oracle(f, edits, lambda);
                for (std::size_t from = 0; from < f.nodes.size(); ++from) {
                    std::vector<std::vector<NodeId>> sets;
                    for (NodeId node : f.nodes) sets.push_back({node});
                    sets.push_back({f.nodes[1], f.nodes[5]});
                    sets.push_back({f.nodes[0], f.nodes.back()});
                    for (std::size_t set = 0; set < sets.size(); ++set) {
                        CAPTURE(seed, variant, from, set, lambda);
                        double optimum = infinity;
                        for (NodeId target : sets[set]) {
                            const auto index = static_cast<std::size_t>(std::find(f.nodes.begin(), f.nodes.end(), target) - f.nodes.begin());
                            optimum = std::min(optimum, distances[from][index]);
                        }
                        if (risk_aware) {
                            verify(f, edits, f.nodes[from], sets[set], risk_aware_path_to_any(f.graph, f.nodes[from], sets[set], model, scenario, lambda), optimum, lambda);
                        } else {
                            const auto d = dijkstra_shortest_path_to_any(f.graph, f.nodes[from], sets[set], model, scenario);
                            const auto a = astar_shortest_path_to_any(f.graph, f.nodes[from], sets[set], model, scenario);
                            verify(f, edits, f.nodes[from], sets[set], d, optimum, 0);
                            verify(f, edits, f.nodes[from], sets[set], a, optimum, 0);
                            REQUIRE(d.status == a.status);
                            // Equal optima may have different directed paths and risk metrics.
                        }
                    }
                }
            }
            REQUIRE(f.graph.node_count() == f.nodes.size()); REQUIRE(f.graph.edge_count() == f.edges.size());
        }
    }
}
}
TEST_CASE("W14 physical target-set searches match independent directed oracle", "[week14][oracle]") {
    exercise(false);
}
TEST_CASE("W14 model manual blocked objectives match independent oracle", "[week14][oracle][scenario]") {
    exercise(true);
}
