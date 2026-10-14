#include <cstdint>
#include <span>
#include <string>
#include <vector>

#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "freight_router/graph_loader.hpp"
#include "freight_router/routing.hpp"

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

    [[nodiscard]] py::dict shortest_path(
        freight_router::NodeId source,
        freight_router::NodeId target
    ) const {
        return route_to_dict(freight_router::dijkstra_shortest_path(graph_, source, target));
    }

    [[nodiscard]] py::dict astar_path(
        freight_router::NodeId source,
        freight_router::NodeId target
    ) const {
        return route_to_dict(freight_router::astar_shortest_path(graph_, source, target));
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
    freight_router::NodeId source,
    freight_router::NodeId target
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
    freight_router::NodeId source,
    freight_router::NodeId target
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
    module.doc() = "Python bindings for the freight router Dijkstra and A* core";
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
        .def("shortest_path", &RouterGraph::shortest_path, "source"_a, "target"_a)
        .def("astar_path", &RouterGraph::astar_path, "source"_a, "target"_a);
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
}
