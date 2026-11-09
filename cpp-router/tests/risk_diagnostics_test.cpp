#include <array>
#include <future>
#include <limits>
#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>
#include "freight_router/risk_diagnostics.hpp"

using namespace freight_router;
namespace {
Graph roads() {
    Graph g{GraphMetadata{"diagnostics", "v1", 1}};
    for (const auto id : {1, 2, 3, 4}) g.add_node({id});
    g.add_edge({10, 1, 2, 100, .1F}); g.add_edge({11, 2, 4, 100, .1F});
    g.add_edge({20, 1, 3, 150, .1F}); g.add_edge({21, 3, 4, 150, .1F});
    return g;
}
const std::array<NodeId, 1> targets{4};
const std::unordered_map<EdgeId, float> model{{10,.9F},{11,.9F},{20,.1F},{21,.1F}};
}
TEST_CASE("diagnostics shares the oracle model while keeping scenario zero separate", "[diagnostics]") {
    const auto g = roads();
    const auto result = compare_diagnostics(g, 1, targets, model, {{10,0},{11,0}}, {}, 2);
    REQUIRE(result.baseline_shortest.route.edges == std::vector<EdgeId>{10,11});
    REQUIRE(result.baseline_safest.route.edges == std::vector<EdgeId>{20,21});
    REQUIRE(result.scenario_safest.route.edges == std::vector<EdgeId>{10,11});
    REQUIRE(*result.baseline_safest.objective_cost == Catch::Approx(360));
    REQUIRE(*result.scenario_safest.objective_cost == 200);
    const auto& s = result.scenario_safest.segments[0];
    REQUIRE(s.ordinal == 0); REQUIRE(s.from == 1); REQUIRE(s.to == 2);
    REQUIRE(*s.model_risk == .9F); REQUIRE(*s.manual_risk == 0);
    REQUIRE(s.effective_risk == 0); REQUIRE(model.at(10) == .9F);
}
TEST_CASE("diagnostics blocking never leaks into baseline and trace", "[diagnostics]") {
    const auto g = roads();
    auto r = compare_diagnostics(g, 1, targets, model, {{10,0}}, {10}, 2);
    REQUIRE(r.scenario_shortest.route.edges == std::vector<EdgeId>{20,21});
    REQUIRE(r.baseline_shortest.route.edges == std::vector<EdgeId>{10,11});
    r = compare_diagnostics(g, 1, targets, model, {}, {10,20}, 2);
    REQUIRE(r.scenario_shortest.route.status == RouteStatus::unreachable);
    REQUIRE(r.scenario_shortest.segments.empty()); REQUIRE_FALSE(r.scenario_shortest.objective_cost);
}
TEST_CASE("diagnostics partial empty zero target and validation", "[diagnostics]") {
    const auto g = roads();
    auto r = compare_diagnostics(g, 1, targets, {{10,.9F}}, {}, {}, 2);
    REQUIRE_FALSE(r.baseline_shortest.segments[1].model_risk);
    REQUIRE(*r.baseline_shortest.objective_cost == 200);
    REQUIRE(r.baseline_safest.route.edges == std::vector<EdgeId>{20,21});
    r = compare_diagnostics(g, 1, targets, {}, {}, {}, 2);
    REQUIRE(r.baseline_safest.route.edges == std::vector<EdgeId>{10,11});
    r = compare_diagnostics(g, 1, targets, model, {}, {}, 0);
    REQUIRE(r.baseline_safest.route.edges == r.baseline_shortest.route.edges);
    const std::array<NodeId, 1> zero{1};
    r = compare_diagnostics(g, 1, zero, model, {}, {10,20}, 2);
    REQUIRE(r.scenario_safest.segments.empty()); REQUIRE(*r.scenario_safest.objective_cost == 0);
    REQUIRE_THROWS(compare_diagnostics(g, 1, zero, {{999,.1F}}, {}, {}, 2));
    REQUIRE_THROWS(compare_diagnostics(g, 1, zero, {}, {{999,0}}, {}, 2));
    REQUIRE_THROWS(compare_diagnostics(g, 1, zero, {}, {}, {999}, 2));
    REQUIRE_THROWS(compare_diagnostics(g, 1, zero, {}, {}, {}, std::numeric_limits<double>::infinity()));
}
TEST_CASE("diagnostics simultaneous comparisons own independent overlays", "[diagnostics]") {
    const auto g = roads();
    auto a = std::async(std::launch::async, [&] {
        return compare_diagnostics(g, 1, targets, model, {}, {10}, 2);
    });
    auto b = std::async(std::launch::async, [&] {
        return compare_diagnostics(g, 1, targets, model, {{10,0},{11,0}}, {}, 2);
    });
    REQUIRE(a.get().scenario_shortest.route.edges == std::vector<EdgeId>{20,21});
    REQUIRE(b.get().scenario_safest.route.edges == std::vector<EdgeId>{10,11});
    REQUIRE(compare_diagnostics(g, 1, targets, model, {}, {}, 2).baseline_shortest.route.edges
        == std::vector<EdgeId>{10,11});
}
