#include <cmath>
#include <cstdint>
#include <limits>
#include <span>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "freight_router/graph_loader.hpp"
#include "freight_router/routing.hpp"
#include "freight_router/risk_diagnostics.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace {

template <typename T>
std::span<const T> as_span(const py::array_t<T, py::array::c_style | py::array::forcecast>& array) {
    const py::buffer_info info = array.request();
    if (info.ndim != 1) {
        throw py::value_error("GraphSnapshot arrays must be one-dimensional");
    }
    return {static_cast<const T*>(info.ptr), static_cast<std::size_t>(info.shape[0])};
}

const char* route_status_name(freight_router::RouteStatus status) {
    switch (status) {
        case freight_router::RouteStatus::ok:
            return "ok";
        case freight_router::RouteStatus::invalid_source:
            return "invalid_source";
        case freight_router::RouteStatus::invalid_target:
            return "invalid_target";
        case freight_router::RouteStatus::unreachable:
            return "unreachable";
    }
    return "unreachable";
}

py::dict route_to_dict(const freight_router::RouteResult& route) {
    const char* status = route_status_name(route.status);
    if (!route.found()) {
        return py::dict(
            "status"_a = status,
            "nodes"_a = std::vector<freight_router::NodeId>{},
            "edges"_a = std::vector<freight_router::EdgeId>{},
            "distance_m"_a = py::none(),
            "weighted_risk"_a = py::none(),
            "max_edge_risk"_a = py::none(),
            "expanded_nodes"_a = route.expanded_nodes
        );
    }
    return py::dict(
        "status"_a = status,
        "nodes"_a = route.nodes,
        "edges"_a = route.edges,
        "distance_m"_a = *route.distance_m,
        "weighted_risk"_a = *route.weighted_risk,
        "max_edge_risk"_a = *route.max_edge_risk,
        "expanded_nodes"_a = route.expanded_nodes
    );
}

freight_router::Graph graph_from_snapshot_arrays(
    const std::string& data_pack_id,
    const std::string& graph_version,
    std::int64_t network_release_id,
    const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& node_ids,
    const py::array_t<double, py::array::c_style | py::array::forcecast>& node_lat,
    const py::array_t<double, py::array::c_style | py::array::forcecast>& node_lon,
    const py::array_t<freight_router::EdgeId, py::array::c_style | py::array::forcecast>& edge_ids,
    const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& edge_from,
    const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& edge_to,
    const py::array_t<double, py::array::c_style | py::array::forcecast>& edge_distance,
    const py::array_t<float, py::array::c_style | py::array::forcecast>& edge_base_risk
) {
    const freight_router::GraphSnapshot snapshot{
        data_pack_id,
        graph_version,
        network_release_id,
        as_span(node_ids),
        as_span(node_lat),
        as_span(node_lon),
        as_span(edge_ids),
        as_span(edge_from),
        as_span(edge_to),
        as_span(edge_distance),
        as_span(edge_base_risk),
    };
    return freight_router::build_graph(snapshot);
}

class NumericInput {
public:
    NumericInput() {
        const py::module_ numpy = py::module_::import("numpy");
        numpy_bool_ = numpy.attr("bool_");
        numpy_real_ = py::make_tuple(numpy.attr("integer"), numpy.attr("floating"));
        // timedelta64 inherits from numpy.integer but is not a real probability.
        numpy_timedelta_ = numpy.attr("timedelta64");
    }

    [[nodiscard]] std::int64_t exact_int64(const py::handle& value, const char* name) const {
        if (PyBool_Check(value.ptr()) || py::isinstance(value, numpy_bool_)
            || py::isinstance<py::array>(value) || !PyIndex_Check(value.ptr())) {
            throw py::value_error(std::string{name} + " must be an exact signed integer");
        }
        PyObject* indexed = PyNumber_Index(value.ptr());
        if (indexed == nullptr) {
            PyErr_Clear();
            throw py::value_error(std::string{name} + " must be an exact signed integer");
        }
        const py::object exact_integer = py::reinterpret_steal<py::object>(indexed);
        const long long parsed = PyLong_AsLongLong(exact_integer.ptr());
        if (PyErr_Occurred() != nullptr) {
            PyErr_Clear();
            throw py::value_error(std::string{name} + " must fit signed int64");
        }
        return static_cast<std::int64_t>(parsed);
    }

    [[nodiscard]] double nonnegative_real_scalar(
        const py::handle& value,
        const char* name,
        double upper_bound = std::numeric_limits<double>::infinity()
    ) const {
        // Positively accept real scalar types, not arbitrary __float__/__index__
        // implementations. Arrays (even 0-D or size-one), booleans and complex
        // values must never reach a potentially lossy numeric conversion.
        if (PyBool_Check(value.ptr())
            || (!PyFloat_Check(value.ptr()) && !PyLong_Check(value.ptr())
                && !py::isinstance(value, numpy_real_))
            || py::isinstance(value, numpy_timedelta_)) {
            throw py::value_error(std::string{name} + " must be a real number");
        }
        // Compare in the input's precision before narrowing longdouble to double
        // (and probabilities to float32). Otherwise e.g. 1 + eps may become 1.
        const py::int_ zero{0};
        const py::float_ upper{upper_bound};
        const int below_zero = PyObject_RichCompareBool(value.ptr(), zero.ptr(), Py_LT);
        if (below_zero < 0) {
            PyErr_Clear();
            throw py::value_error(std::string{name} + " must be a real number");
        }
        const int above_upper = PyObject_RichCompareBool(value.ptr(), upper.ptr(), Py_GT);
        if (above_upper < 0) {
            PyErr_Clear();
            throw py::value_error(std::string{name} + " must be a real number");
        }
        if (below_zero || above_upper) {
            throw py::value_error(std::string{name} + " is outside its allowed range");
        }
        const double parsed = PyLong_Check(value.ptr())
            ? PyLong_AsDouble(value.ptr())
            : PyFloat_AsDouble(value.ptr());
        if (PyErr_Occurred() != nullptr) {
            PyErr_Clear();
            throw py::value_error(std::string{name} + " must be a finite real number");
        }
        if (!std::isfinite(parsed)) {
            throw py::value_error(std::string{name} + " must be a finite real number");
        }
        return parsed;
    }

private:
    py::object numpy_bool_;
    py::object numpy_real_;
    py::object numpy_timedelta_;
};

std::unordered_map<freight_router::EdgeId, float> risk_map_from_arrays(
    const freight_router::Graph& graph,
    const NumericInput& input,
    const py::sequence& edge_ids,
    const py::sequence& probabilities
) {
    const auto require_one_dimension = [](const py::sequence& values, const char* name) {
        if (py::isinstance<py::array>(values)
            && py::reinterpret_borrow<py::array>(values).ndim() != 1) {
            throw py::value_error(std::string{name} + " must be one-dimensional");
        }
    };
    require_one_dimension(edge_ids, "risk edge IDs");
    require_one_dimension(probabilities, "risk probabilities");

    const py::ssize_t size = py::len(edge_ids);
    if (size != static_cast<py::ssize_t>(py::len(probabilities))) {
        throw py::value_error("risk edge IDs and probabilities must have the same length");
    }

    std::unordered_map<freight_router::EdgeId, float> overrides;
    overrides.reserve(static_cast<std::size_t>(size));
    for (py::ssize_t index = 0; index < size; ++index) {
        const py::object edge_value = edge_ids[index];
        const freight_router::EdgeId edge_id = input.exact_int64(edge_value, "risk edge ID");

        const py::object probability_value = probabilities[index];
        const double parsed_probability = input.nonnegative_real_scalar(
            probability_value, "risk probability", 1.0
        );
        if (!graph.contains_edge(edge_id)) {
            throw py::value_error("risk overlay contains an unknown edge ID");
        }
        if (!overrides.emplace(edge_id, static_cast<float>(parsed_probability)).second) {
            throw py::value_error("risk overlay contains a duplicate edge ID");
        }
    }
    return overrides;
}

freight_router::RiskField risk_field_from_arrays(
    const freight_router::Graph& graph, const NumericInput& input,
    const py::sequence& edge_ids, const py::sequence& probabilities,
    const py::sequence* blocked_ids = nullptr
) {
    auto overrides = risk_map_from_arrays(graph, input, edge_ids, probabilities);
    std::unordered_set<freight_router::EdgeId> blocked;
    if (blocked_ids != nullptr) {
        if (py::isinstance<py::array>(*blocked_ids)
            && py::reinterpret_borrow<py::array>(*blocked_ids).ndim() != 1) {
            throw py::value_error("blocked edge IDs must be one-dimensional");
        }
        for (const auto value : *blocked_ids) {
            const auto edge_id = input.exact_int64(value, "blocked edge ID");
            if (!graph.contains_edge(edge_id)) {
                throw py::value_error("scenario contains an unknown blocked edge ID");
            }
            if (!blocked.emplace(edge_id).second) {
                throw py::value_error("scenario contains a duplicate blocked edge ID");
            }
        }
    }
    return freight_router::RiskField{std::move(overrides), std::move(blocked)};
}

std::vector<freight_router::NodeId> target_ids(const NumericInput& input, const py::sequence& values) {
    if (py::isinstance<py::array>(values) && py::reinterpret_borrow<py::array>(values).ndim() != 1) {
        throw py::value_error("target node IDs must be one-dimensional");
    }
    std::vector<freight_router::NodeId> result;
    result.reserve(py::len(values));
    for (const auto value : values) {
        result.push_back(input.exact_int64(value, "target node ID"));
    }
    return result;
}

py::dict diagnostics_to_dict(const freight_router::RouteDiagnostics& result) {
    py::list segments;
    for (const auto& s : result.segments) {
        segments.append(py::dict("ordinal"_a=s.ordinal, "edge_id"_a=s.edge_id,
            "from_node_id"_a=s.from, "to_node_id"_a=s.to, "distance_m"_a=s.distance_m,
            "base_risk"_a=s.base_risk, "model_risk"_a=py::cast(s.model_risk),
            "manual_risk"_a=py::cast(s.manual_risk), "effective_risk"_a=s.effective_risk,
            "source"_a=s.manual_risk.has_value() ? "scenario" : s.model_risk.has_value() ? "model" : "base",
            "objective_cost"_a=s.objective_cost));
    }
    return py::dict("route"_a=route_to_dict(result.route), "segments"_a=segments,
        "objective_cost"_a=py::cast(result.objective_cost));
}

class RouterGraph {
public:
    RouterGraph(
        const std::string& data_pack_id,
        const std::string& graph_version,
        std::int64_t network_release_id,
        const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& node_ids,
        const py::array_t<double, py::array::c_style | py::array::forcecast>& node_lat,
        const py::array_t<double, py::array::c_style | py::array::forcecast>& node_lon,
        const py::array_t<freight_router::EdgeId, py::array::c_style | py::array::forcecast>& edge_ids,
        const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& edge_from,
        const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& edge_to,
        const py::array_t<double, py::array::c_style | py::array::forcecast>& edge_distance,
        const py::array_t<float, py::array::c_style | py::array::forcecast>& edge_base_risk
    )
        : graph_(graph_from_snapshot_arrays(
              data_pack_id,
              graph_version,
              network_release_id,
              node_ids,
              node_lat,
              node_lon,
              edge_ids,
              edge_from,
              edge_to,
              edge_distance,
              edge_base_risk
          )) {}

    [[nodiscard]] const freight_router::GraphMetadata& metadata() const {
        return graph_.metadata().value();
    }

    [[nodiscard]] py::dict shortest_path_to_any(
        const py::object& source_value, const py::sequence& targets, bool astar = false
    ) const {
        const NumericInput input;
        const auto source = input.exact_int64(source_value, "source node ID");
        const auto ids = target_ids(input, targets);
        return route_to_dict(astar
            ? freight_router::astar_shortest_path_to_any(graph_, source, ids)
            : freight_router::dijkstra_shortest_path_to_any(graph_, source, ids));
    }

    [[nodiscard]] py::dict risk_path_to_any(
        const py::object& source_value, const py::sequence& targets,
        const py::sequence& edge_ids, const py::sequence& probabilities,
        const py::object& lambda_value, bool aware
    ) const {
        const NumericInput input;
        const auto source = input.exact_int64(source_value, "source node ID");
        const auto ids = target_ids(input, targets);
        const auto field = risk_field_from_arrays(graph_, input, edge_ids, probabilities);
        const double lambda = input.nonnegative_real_scalar(lambda_value, "risk lambda");
        return route_to_dict(aware
            ? freight_router::risk_aware_path_to_any(graph_, source, ids, field, lambda)
            : freight_router::dijkstra_shortest_path_to_any(graph_, source, ids, field));
    }

    [[nodiscard]] py::dict scenario_path(
        const py::object& source_value, const py::sequence& targets,
        const py::sequence& blocked_ids, const py::sequence& edge_ids,
        const py::sequence& probabilities, const py::object& lambda_value, bool aware
    ) const {
        const NumericInput input;
        const auto source = input.exact_int64(source_value, "source node ID");
        const auto ids = target_ids(input, targets);
        const auto field = risk_field_from_arrays(
            graph_, input, edge_ids, probabilities, &blocked_ids
        );
        const double lambda = input.nonnegative_real_scalar(lambda_value, "risk lambda");
        return route_to_dict(aware
            ? freight_router::risk_aware_path_to_any(graph_, source, ids, field, lambda)
            : freight_router::dijkstra_shortest_path_to_any(graph_, source, ids, field));
    }

    [[nodiscard]] py::dict shortest_path(
        const py::object& source_value,
        const py::object& target_value
    ) const {
        const NumericInput input;
        const auto source = input.exact_int64(source_value, "source node ID");
        const auto target = input.exact_int64(target_value, "target node ID");
        return route_to_dict(freight_router::dijkstra_shortest_path(graph_, source, target));
    }

    [[nodiscard]] py::dict astar_path(
        const py::object& source_value,
        const py::object& target_value
    ) const {
        const NumericInput input;
        const auto source = input.exact_int64(source_value, "source node ID");
        const auto target = input.exact_int64(target_value, "target node ID");
        return route_to_dict(freight_router::astar_shortest_path(graph_, source, target));
    }

    [[nodiscard]] py::dict shortest_path_with_risk(
        const py::object& source_value,
        const py::object& target_value,
        const py::sequence& edge_ids,
        const py::sequence& probabilities
    ) const {
        const NumericInput input;
        const auto source = input.exact_int64(source_value, "source node ID");
        const auto target = input.exact_int64(target_value, "target node ID");
        const freight_router::RiskField risk_field = risk_field_from_arrays(
            graph_, input, edge_ids, probabilities
        );
        return route_to_dict(
            freight_router::dijkstra_shortest_path(graph_, source, target, risk_field)
        );
    }

    [[nodiscard]] py::dict risk_aware_path(
        const py::object& source_value,
        const py::object& target_value,
        const py::sequence& edge_ids,
        const py::sequence& probabilities,
        const py::object& risk_lambda_value
    ) const {
        const NumericInput input;
        const auto source = input.exact_int64(source_value, "source node ID");
        const auto target = input.exact_int64(target_value, "target node ID");
        const double risk_lambda = input.nonnegative_real_scalar(risk_lambda_value, "risk lambda");
        const freight_router::RiskField risk_field = risk_field_from_arrays(
            graph_, input, edge_ids, probabilities
        );
        return route_to_dict(
            freight_router::risk_aware_path(graph_, source, target, risk_field, risk_lambda)
        );
    }

    // W11 boundary shared by both scenario spellings; W7 signatures stay intact.
    [[nodiscard]] py::dict scenario_overlay_path(
        const py::object& source_value, const py::sequence& targets,
        const py::sequence& blocked_ids, const py::sequence& edge_ids,
        const py::sequence& probabilities, const py::object& lambda_value,
        const py::object& aware_value
    ) const {
        const NumericInput input;
        const auto source = input.exact_int64(source_value, "source node ID");
        const auto ids = target_ids(input, targets);
        const auto field = risk_field_from_arrays(graph_, input, edge_ids, probabilities);
        const double lambda = input.nonnegative_real_scalar(lambda_value, "risk lambda");
        if (!py::isinstance<py::bool_>(aware_value)) {
            throw py::value_error("aware must be a boolean");
        }
        const bool aware = aware_value.cast<bool>();
        if (py::isinstance<py::array>(blocked_ids)
            && py::reinterpret_borrow<py::array>(blocked_ids).ndim() != 1) {
            throw py::value_error("blocked edge IDs must be one-dimensional");
        }
        std::unordered_set<freight_router::EdgeId> blocked;
        for (const auto value : blocked_ids) {
            const auto id = input.exact_int64(value, "blocked edge ID");
            if (!blocked.emplace(id).second) {
                throw py::value_error("scenario contains a duplicate blocked edge ID");
            }
        }
        const freight_router::ScenarioOverlay scenario{graph_, {}, std::move(blocked)};
        freight_router::RouteResult route;
        {
            // All Python inputs are owned C++ values before concurrent search.
            py::gil_scoped_release release;
            route = aware
                ? freight_router::risk_aware_path_to_any(graph_, source, ids, field, scenario, lambda)
                : freight_router::dijkstra_shortest_path_to_any(graph_, source, ids, field, scenario);
        }
        return route_to_dict(route);
    }

    [[nodiscard]] py::dict compare_diagnostics(
        const py::object& source_value, const py::sequence& targets,
        const py::sequence& model_ids, const py::sequence& model_risks,
        const py::sequence& manual_ids, const py::sequence& manual_risks,
        const py::sequence& blocked_ids, const py::object& lambda_value
    ) const {
        const NumericInput input;
        const auto source = input.exact_int64(source_value, "source node ID");
        const auto ids = target_ids(input, targets);
        const auto model = risk_map_from_arrays(graph_, input, model_ids, model_risks);
        const auto manual = risk_map_from_arrays(graph_, input, manual_ids, manual_risks);
        const double lambda = input.nonnegative_real_scalar(lambda_value, "risk lambda");
        if (py::isinstance<py::array>(blocked_ids)
            && py::reinterpret_borrow<py::array>(blocked_ids).ndim() != 1) {
            throw py::value_error("blocked edge IDs must be one-dimensional");
        }
        std::unordered_set<freight_router::EdgeId> blocked;
        for (const auto value : blocked_ids) {
            const auto id = input.exact_int64(value, "blocked edge ID");
            if (!blocked.emplace(id).second) throw py::value_error("duplicate blocked edge ID");
        }
        freight_router::DiagnosticComparison result;
        {
            py::gil_scoped_release release;
            result = freight_router::compare_diagnostics(graph_, source, ids, model, manual, blocked, lambda);
        }
        return py::dict(
            "baseline"_a=py::dict("shortest"_a=diagnostics_to_dict(result.baseline_shortest),
                "safest"_a=diagnostics_to_dict(result.baseline_safest)),
            "scenario"_a=py::dict("shortest"_a=diagnostics_to_dict(result.scenario_shortest),
                "safest"_a=diagnostics_to_dict(result.scenario_safest)));
    }

private:
    freight_router::Graph graph_;
};

py::dict shortest_path_from_snapshot(
    const std::string& data_pack_id,
    const std::string& graph_version,
    std::int64_t network_release_id,
    const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& node_ids,
    const py::array_t<double, py::array::c_style | py::array::forcecast>& node_lat,
    const py::array_t<double, py::array::c_style | py::array::forcecast>& node_lon,
    const py::array_t<freight_router::EdgeId, py::array::c_style | py::array::forcecast>& edge_ids,
    const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& edge_from,
    const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& edge_to,
    const py::array_t<double, py::array::c_style | py::array::forcecast>& edge_distance,
    const py::array_t<float, py::array::c_style | py::array::forcecast>& edge_base_risk,
    const py::object& source,
    const py::object& target
) {
    const RouterGraph graph{
        data_pack_id,
        graph_version,
        network_release_id,
        node_ids,
        node_lat,
        node_lon,
        edge_ids,
        edge_from,
        edge_to,
        edge_distance,
        edge_base_risk,
    };
    return graph.shortest_path(source, target);
}

py::dict astar_path_from_snapshot(
    const std::string& data_pack_id,
    const std::string& graph_version,
    std::int64_t network_release_id,
    const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& node_ids,
    const py::array_t<double, py::array::c_style | py::array::forcecast>& node_lat,
    const py::array_t<double, py::array::c_style | py::array::forcecast>& node_lon,
    const py::array_t<freight_router::EdgeId, py::array::c_style | py::array::forcecast>& edge_ids,
    const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& edge_from,
    const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>& edge_to,
    const py::array_t<double, py::array::c_style | py::array::forcecast>& edge_distance,
    const py::array_t<float, py::array::c_style | py::array::forcecast>& edge_base_risk,
    const py::object& source,
    const py::object& target
) {
    const RouterGraph graph{
        data_pack_id,
        graph_version,
        network_release_id,
        node_ids,
        node_lat,
        node_lon,
        edge_ids,
        edge_from,
        edge_to,
        edge_distance,
        edge_base_risk,
    };
    return graph.astar_path(source, target);
}

}

PYBIND11_MODULE(freight_router_py, module) {
    module.doc() = "Python bindings for Dijkstra, A*, and risk-aware freight routing";
    // Additive benchmark provenance; independent of routing/scenario methods.
    module.attr("build_metadata") = py::dict(
        "configuration"_a = FREIGHT_ROUTER_BUILD_CONFIG,
        "ndebug"_a =
#ifdef NDEBUG
        true,
#else
        false,
#endif
        "compiler"_a =
#if defined(__clang__)
        "clang-" __clang_version__
#elif defined(__GNUC__)
        "gcc-" __VERSION__
#elif defined(_MSC_VER)
        std::string{"msvc-"} + std::to_string(_MSC_VER)
#else
        "unknown"
#endif
    );
    py::register_exception<freight_router::GraphLoadError>(module, "GraphLoadError");
    py::enum_<freight_router::GraphLoadErrorCode>(module, "GraphLoadErrorCode")
        .value("invalid_metadata", freight_router::GraphLoadErrorCode::invalid_metadata)
        .value(
            "node_array_size_mismatch",
            freight_router::GraphLoadErrorCode::node_array_size_mismatch
        )
        .value(
            "edge_array_size_mismatch",
            freight_router::GraphLoadErrorCode::edge_array_size_mismatch
        )
        .value("duplicate_node_id", freight_router::GraphLoadErrorCode::duplicate_node_id)
        .value("duplicate_edge_id", freight_router::GraphLoadErrorCode::duplicate_edge_id)
        .value("missing_edge_endpoint", freight_router::GraphLoadErrorCode::missing_edge_endpoint)
        .value("invalid_coordinate", freight_router::GraphLoadErrorCode::invalid_coordinate)
        .value("invalid_edge_distance", freight_router::GraphLoadErrorCode::invalid_edge_distance)
        .value("invalid_edge_risk", freight_router::GraphLoadErrorCode::invalid_edge_risk);
    py::class_<RouterGraph>(module, "RouterGraph")
        .def(
            py::init<
                const std::string&,
                const std::string&,
                std::int64_t,
                const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>&,
                const py::array_t<double, py::array::c_style | py::array::forcecast>&,
                const py::array_t<double, py::array::c_style | py::array::forcecast>&,
                const py::array_t<freight_router::EdgeId, py::array::c_style | py::array::forcecast>&,
                const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>&,
                const py::array_t<freight_router::NodeId, py::array::c_style | py::array::forcecast>&,
                const py::array_t<double, py::array::c_style | py::array::forcecast>&,
                const py::array_t<float, py::array::c_style | py::array::forcecast>&
            >(),
            "data_pack_id"_a,
            "graph_version"_a,
            "network_release_id"_a,
            "node_ids"_a,
            "node_lat"_a,
            "node_lon"_a,
            "edge_ids"_a,
            "edge_from"_a,
            "edge_to"_a,
            "edge_distance"_a,
            "edge_base_risk"_a
        )
        .def_property_readonly("data_pack_id", [](const RouterGraph& graph) {
            return graph.metadata().data_pack_id;
        })
        .def_property_readonly("graph_version", [](const RouterGraph& graph) {
            return graph.metadata().graph_version;
        })
        .def_property_readonly("network_release_id", [](const RouterGraph& graph) {
            return graph.metadata().network_release_id;
        })
        .def("shortest_path", &RouterGraph::shortest_path, "source"_a, "target"_a)
        .def("compare_diagnostics", &RouterGraph::compare_diagnostics,
            "source"_a, "targets"_a, "model_ids"_a, "model_risks"_a,
            "manual_ids"_a, "manual_risks"_a, "blocked_ids"_a, "risk_lambda"_a)
        .def("scenario_overlay_path", &RouterGraph::scenario_overlay_path,
            "source"_a, "targets"_a, "blocked_ids"_a, "risk_edge_ids"_a,
            "probabilities"_a, "risk_lambda"_a, "aware"_a)
        .def("shortest_path_to_any", [](const RouterGraph& graph, const py::object& source,
                                       const py::sequence& targets) {
            return graph.shortest_path_to_any(source, targets);
        }, "source"_a, "targets"_a)
        .def("astar_path_to_any", [](const RouterGraph& graph, const py::object& source,
                                    const py::sequence& targets) {
            return graph.shortest_path_to_any(source, targets, true);
        }, "source"_a, "targets"_a)
        .def("shortest_path_with_risk_to_any", [](const RouterGraph& graph,
            const py::object& source, const py::sequence& targets,
            const py::sequence& edges, const py::sequence& probabilities) {
            return graph.risk_path_to_any(source, targets, edges, probabilities, py::int_(0), false);
        }, "source"_a, "targets"_a, "edge_ids"_a, "probabilities"_a)
        .def("risk_aware_path_to_any", [](const RouterGraph& graph,
            const py::object& source, const py::sequence& targets,
            const py::sequence& edges, const py::sequence& probabilities, const py::object& lambda) {
            return graph.risk_path_to_any(source, targets, edges, probabilities, lambda, true);
        }, "source"_a, "targets"_a, "edge_ids"_a, "probabilities"_a, "risk_lambda"_a)
        .def("astar_path", &RouterGraph::astar_path, "source"_a, "target"_a)
        .def("scenario_path", &RouterGraph::scenario_path,
            "source"_a, "targets"_a, "blocked_ids"_a, "risk_edge_ids"_a,
            "probabilities"_a, "risk_lambda"_a, "aware"_a)
        .def(
            "shortest_path_with_risk",
            &RouterGraph::shortest_path_with_risk,
            "source"_a,
            "target"_a,
            "edge_ids"_a,
            "probabilities"_a
        )
        .def(
            "risk_aware_path",
            &RouterGraph::risk_aware_path,
            "source"_a,
            "target"_a,
            "edge_ids"_a,
            "probabilities"_a,
            "risk_lambda"_a
        );
    module.def(
        "shortest_path_from_snapshot",
        &shortest_path_from_snapshot,
        "data_pack_id"_a,
        "graph_version"_a,
        "network_release_id"_a,
        "node_ids"_a,
        "node_lat"_a,
        "node_lon"_a,
        "edge_ids"_a,
        "edge_from"_a,
        "edge_to"_a,
        "edge_distance"_a,
        "edge_base_risk"_a,
        "source"_a,
        "target"_a
    );
    module.def(
        "astar_path_from_snapshot",
        &astar_path_from_snapshot,
        "data_pack_id"_a,
        "graph_version"_a,
        "network_release_id"_a,
        "node_ids"_a,
        "node_lat"_a,
        "node_lon"_a,
        "edge_ids"_a,
        "edge_from"_a,
        "edge_to"_a,
        "edge_distance"_a,
        "edge_base_risk"_a,
        "source"_a,
        "target"_a
    );

    // Both public spellings share validation, owned inputs and GIL release.
    // Assign last so an older scenario_path binding cannot shadow this handler.
    const py::object router_graph_type = module.attr("RouterGraph");
    router_graph_type.attr("scenario_path") = router_graph_type.attr("scenario_overlay_path");
}
