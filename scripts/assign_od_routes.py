"""Assign baseline road OD routes using the existing C++ GraphSnapshot v0 binding.

Run with python -m scripts.assign_od_routes --help. No synthetic/straight-line fallback.
"""
from __future__ import annotations

import argparse
from contextlib import nullcontext

from backend.app.db import connect


def assign_routes(network_release_id: int, graph_version: str, assignment_version: str,
                  freight_release_id: int, *, connection=None) -> int:
    import freight_router_py

    if not graph_version.strip() or not assignment_version.strip():
        raise ValueError("Graph and assignment versions must be nonempty")
    with (connect() if connection is None else nullcontext(connection)) as conn:
        # Serialize ingestion against graph/connector edits for this batch.
        conn.execute("LOCK TABLE core.road_nodes, core.road_edges, core.zone_connectors, "
                     "core.freight_flows IN SHARE MODE")
        conn.execute("LOCK TABLE analytics.od_route_assignments IN SHARE ROW EXCLUSIVE MODE")
        args = (network_release_id, graph_version)
        nodes = conn.execute("""SELECT id,ST_Y(geom) AS lat,ST_X(geom) AS lon
            FROM core.road_nodes WHERE network_release_id=%s AND graph_version=%s ORDER BY id""", args).fetchall()
        edges = conn.execute("""SELECT id,from_node_id,to_node_id,length_m FROM core.road_edges
            WHERE network_release_id=%s AND graph_version=%s ORDER BY id""", args).fetchall()
        if not nodes:
            raise ValueError("Unknown or empty graph snapshot")
        graph = freight_router_py.RouterGraph(
            "database", graph_version, network_release_id,
            [n['id'] for n in nodes], [n['lat'] for n in nodes], [n['lon'] for n in nodes],
            [e['id'] for e in edges], [e['from_node_id'] for e in edges],
            [e['to_node_id'] for e in edges], [e['length_m'] for e in edges], [0.0] * len(edges))
        pairs = conn.execute("""SELECT DISTINCT origin_zone_id,destination_zone_id
            FROM core.freight_flows f JOIN core.transport_modes m ON m.id=f.transport_mode_id
            WHERE f.source_release_id=%s AND m.code='road'
            ORDER BY origin_zone_id,destination_zone_id""", (freight_release_id,)).fetchall()
        if not pairs:
            raise ValueError("Freight release has no road OD pairs")
        for pair in pairs:
            connectors = []
            for key in ('origin_zone_id', 'destination_zone_id'):
                connector = conn.execute("""SELECT * FROM core.zone_connectors
                    WHERE zone_id=%s AND network_release_id=%s AND graph_version=%s""",
                    (pair[key], *args)).fetchone()
                if connector is None:
                    raise ValueError(f"Missing connector for zone {pair[key]}; load connectors first")
                connectors.append(connector)
            origin, destination = connectors
            result = {'status': 'unresolved', 'distance_m': None, 'edges': []}
            if all(c['status'] == 'resolved' and c['validated'] for c in connectors):
                result = dict(graph.shortest_path(origin['road_node_id'], destination['road_node_id']))
                if result['status'] not in ('ok', 'unreachable'):
                    raise ValueError(f"Router rejected stored nodes: {result['status']}")
            route_id = conn.execute("""INSERT INTO analytics.od_route_assignments
                (origin_zone_id,destination_zone_id,network_release_id,graph_version,
                 origin_connector_id,destination_connector_id,assignment_version,status,distance_m)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (origin_zone_id,destination_zone_id,network_release_id,graph_version,assignment_version)
                DO NOTHING RETURNING id""", (
                    pair['origin_zone_id'], pair['destination_zone_id'], *args,
                    origin['id'], destination['id'], assignment_version, result['status'],
                    result['distance_m'] if result['status'] == 'ok' else None)).fetchone()
            if route_id is None:
                # Versioned output is immutable: reruns must match, never silently overwrite.
                existing = conn.execute("""SELECT id,status,distance_m FROM analytics.od_route_assignments
                    WHERE origin_zone_id=%s AND destination_zone_id=%s AND network_release_id=%s
                      AND graph_version=%s AND assignment_version=%s""",
                    (pair['origin_zone_id'],pair['destination_zone_id'],*args,assignment_version)).fetchone()
                saved_edges = conn.execute("SELECT edge_id FROM analytics.od_route_edges "
                    "WHERE assignment_id=%s ORDER BY sequence_no", (existing['id'],)).fetchall()
                if (existing['status'] != result['status']
                    or [e['edge_id'] for e in saved_edges] != list(result['edges'])
                    or (result['status'] == 'ok' and abs(existing['distance_m']-result['distance_m']) > .001)):
                    raise ValueError("Existing assignment differs; use a new assignment version")
                continue
            for index, edge_id in enumerate(result['edges']):
                conn.execute("""INSERT INTO analytics.od_route_edges
                    (assignment_id,sequence_no,edge_id,network_release_id,graph_version)
                    VALUES (%s,%s,%s,%s,%s)""", (route_id['id'],index,edge_id,*args))
        conn.execute("SET CONSTRAINTS ALL IMMEDIATE")
        conn.execute("REFRESH MATERIALIZED VIEW analytics.mv_edge_freight_load")
        return len(pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--network-release-id', type=int, required=True)
    parser.add_argument('--graph-version', required=True)
    parser.add_argument('--assignment-version', required=True)
    parser.add_argument('--freight-release-id', type=int, required=True)
    args = parser.parse_args()
    count = assign_routes(args.network_release_id,args.graph_version,args.assignment_version,args.freight_release_id)
    print(f"Assigned/verified {count} OD pairs; edge freight load refreshed")


if __name__ == '__main__':
    main()
