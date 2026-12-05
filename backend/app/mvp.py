from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.app import db
from backend.app.routing import DATA_PACKS
from backend.app.schemas import FreightExposureResponse


class MapLayer(BaseModel):
    type: str = 'FeatureCollection'
    features: list[dict[str, Any]]
    total: int = Field(ge=0)
    truncated: bool


class MvpContext(BaseModel):
    run_id: str
    hazard_id: str
    hazard_key: str
    hazard_type: str
    hazard_source: str
    hazard_provenance: str
    freight_provenance: str
    network_provenance: str
    network_release_id: str
    graph_version: str
    impact_version: str
    computed_at: str
    routing_data_pack: None = None
    routing_unavailable_reason: str = (
        "ML API не подтверждает выпуск события и расчёт: ML-слой и сравнение маршрутов недоступны."
    )


class MvpRoute(BaseModel):
    assignment_id: str
    origin: str
    destination: str
    origin_node_id: str
    destination_node_id: str


class MvpResponse(BaseModel):
    context: MvpContext
    exposure: FreightExposureResponse
    layers: dict[str, MapLayer]
    routes: list[MvpRoute]
    routes_truncated: bool


LIMIT = 2000
router = APIRouter(prefix='/api/v1')


def layer(conn, query, params):
    rows = conn.execute(query + ' LIMIT %s', (*params, LIMIT + 1)).fetchall()
    total = rows[0]['feature_count'] if rows else 0
    return dict(type='FeatureCollection', features=[{
        'type': 'Feature', 'geometry': row['geometry'],
        'properties': {k: v for k, v in row.items() if k not in ('geometry', 'feature_count')},
    } for row in rows[:LIMIT]], total=total, truncated=total > LIMIT)


def snapshot(run_id, freight_release_id, assignment_version, period_start, period_end):
    with db.connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        conn.execute("SET LOCAL statement_timeout='30s'")
        context = conn.execute('''
            SELECT r.id::text AS run_id,h.id::text AS hazard_id,h.source_record_id AS hazard_key,
                t.name AS hazard_type,s.code AS hazard_source,hr.provenance_kind AS hazard_provenance,
                fr.provenance_kind AS freight_provenance,nr.provenance_kind AS network_provenance,
                r.network_release_id::text,r.graph_version,r.impact_version,r.computed_at::text,
                (h.start_at < %s::date::timestamp AT TIME ZONE 'UTC'
                 AND (h.end_at IS NULL OR h.end_at >= %s::date::timestamp AT TIME ZONE 'UTC')) AS temporal_overlap
            FROM analytics.impact_runs r JOIN core.hazard_events h ON h.id=r.hazard_id
            JOIN core.hazard_types t ON t.id=h.hazard_type_id
            JOIN meta.dataset_releases hr ON hr.id=h.source_release_id
            JOIN meta.data_sources s ON s.id=hr.source_id
            JOIN meta.dataset_releases nr ON nr.id=r.network_release_id
            JOIN meta.dataset_releases fr ON fr.id=%s
            WHERE r.id=%s AND EXISTS (SELECT 1 FROM analytics.od_route_assignments a
                WHERE (a.network_release_id,a.graph_version,a.assignment_version)=(r.network_release_id,r.graph_version,%s))
        ''', (period_end, period_start, freight_release_id, run_id, assignment_version)).fetchone()
        if context is None:
            raise LookupError('Unknown run, freight release or assignment version')
        commodities = conn.execute('''
            SELECT commodity_id::text,commodity,total_flows,assigned_flows,exposed_flows,
                   total_tonnage::double precision,exposed_tonnage::double precision
            FROM analytics.freight_exposure(%s,%s,%s,%s,%s)
        ''', (run_id, freight_release_id, assignment_version, period_start, period_end)).fetchall()
        exposure = dict(run_id=str(run_id), freight_release_id=str(freight_release_id),
                        assignment_version=assignment_version, period_start=period_start,
                        period_end=period_end, temporal_overlap=context.pop('temporal_overlap'),
                        commodities=commodities)
        graph = (context['network_release_id'], context['graph_version'])
        roads = layer(conn, '''
            SELECT e.id::text AS edge_id,e.from_node_id::text,e.to_node_id::text,e.length_m,
                   e.road_class,ST_AsGeoJSON(e.geom)::json AS geometry,count(*) OVER() AS feature_count
            FROM core.road_edges e WHERE (e.network_release_id,e.graph_version)=(%s,%s) ORDER BY e.id
        ''', graph)
        hazards = layer(conn, '''
            SELECT g.id::text AS geometry_id,g.hazard_id::text,g.geometry_method,g.confidence,
                   t.name,s.code AS source_code,h.source_record_id,
                   h.start_at::text,h.end_at::text,
                   ST_AsGeoJSON(g.geom)::json AS geometry,count(*) OVER() AS feature_count
            FROM core.hazard_geometries g
            JOIN core.hazard_events h ON h.id=g.hazard_id
            JOIN core.hazard_types t ON t.id=h.hazard_type_id
            JOIN meta.dataset_releases r ON r.id=h.source_release_id
            JOIN meta.data_sources s ON s.id=r.source_id
            WHERE g.hazard_id=%s ORDER BY g.id
        ''', (context['hazard_id'],))
        zones = layer(conn, '''
            WITH flows AS (
                SELECT f.* FROM core.freight_flows f JOIN core.transport_modes m ON m.id=f.transport_mode_id
                WHERE f.source_release_id=%s AND f.period_start=%s AND f.period_end=%s AND m.code='road'
            ), outbound AS (
                SELECT origin_zone_id, sum(tonnage) AS tonnage FROM flows GROUP BY origin_zone_id
            ), selected AS (SELECT origin_zone_id AS id FROM flows UNION SELECT destination_zone_id FROM flows)
            SELECT z.id::text AS zone_id,z.name,ST_AsGeoJSON(z.geom)::json AS geometry,
                coalesce(o.tonnage,0)::double precision AS outbound_tonnage,
                count(*) OVER() AS feature_count
            FROM core.freight_zones z JOIN selected s ON s.id=z.id
            LEFT JOIN outbound o ON o.origin_zone_id=z.id ORDER BY z.id
        ''', (freight_release_id, period_start, period_end))
        affected = layer(conn, '''
            SELECT e.id::text AS edge_id,i.full_edge_length_m,ST_AsGeoJSON(e.geom)::json AS geometry,
                count(*) OVER() AS feature_count
            FROM analytics.hazard_road_impacts i JOIN core.road_edges e
              ON (e.id,e.network_release_id,e.graph_version)=(i.edge_id,i.network_release_id,i.graph_version)
            WHERE i.run_id=%s ORDER BY e.id
        ''', (run_id,))
        loads = layer(conn, '''
            WITH selected AS (
                SELECT DISTINCT f.id,f.tonnage,r.edge_id,a.network_release_id,a.graph_version
                FROM core.freight_flows f JOIN core.transport_modes m ON m.id=f.transport_mode_id AND m.code='road'
                JOIN analytics.od_route_assignments a ON (a.origin_zone_id,a.destination_zone_id)=(f.origin_zone_id,f.destination_zone_id)
                JOIN analytics.od_route_edges r ON r.assignment_id=a.id
                WHERE f.source_release_id=%s AND f.period_start=%s AND f.period_end=%s
                  AND (a.network_release_id,a.graph_version,a.assignment_version)=(%s,%s,%s) AND a.status='ok'
            ), totals AS (
                SELECT edge_id,network_release_id,graph_version,sum(tonnage)::double precision AS tonnage
                FROM selected GROUP BY edge_id,network_release_id,graph_version
            ) SELECT t.edge_id::text,t.tonnage,ST_AsGeoJSON(e.geom)::json AS geometry,count(*) OVER() AS feature_count
            FROM totals t JOIN core.road_edges e ON (e.id,e.network_release_id,e.graph_version)=(t.edge_id,t.network_release_id,t.graph_version)
            ORDER BY t.edge_id
        ''', (freight_release_id, period_start, period_end, *graph, assignment_version))
        routes = conn.execute('''
            SELECT a.id::text AS assignment_id,o.name AS origin,d.name AS destination,
                   oc.road_node_id::text AS origin_node_id,dc.road_node_id::text AS destination_node_id
            FROM analytics.od_route_assignments a
            JOIN core.freight_zones o ON o.id=a.origin_zone_id JOIN core.freight_zones d ON d.id=a.destination_zone_id
            JOIN core.zone_connectors oc ON oc.id=a.origin_connector_id JOIN core.zone_connectors dc ON dc.id=a.destination_connector_id
            WHERE (a.network_release_id,a.graph_version,a.assignment_version)=(%s,%s,%s) AND a.status='ok'
              AND EXISTS (SELECT 1 FROM core.freight_flows f JOIN core.transport_modes m ON m.id=f.transport_mode_id
                  WHERE (f.origin_zone_id,f.destination_zone_id)=(a.origin_zone_id,a.destination_zone_id)
                    AND f.source_release_id=%s AND f.period_start=%s AND f.period_end=%s AND m.code='road')
            ORDER BY a.id LIMIT 201
        ''', (*graph, assignment_version, freight_release_id, period_start, period_end)).fetchall()
        return dict(context=context, exposure=exposure,
                    layers=dict(roads=roads,hazards=hazards,freight=zones,affected=affected,load=loads),
                    routes=routes[:200], routes_truncated=len(routes)>200)


def routing_pack(registry, result):
    context, roads = result['context'], result['layers']['roads']
    if roads['truncated']:
        return None
    for name in DATA_PACKS:
        entry = registry.entry_for(name).snapshot
        if (str(entry.network_release_id), entry.graph_version) != (context['network_release_id'], context['graph_version']):
            continue
        actual = {f['properties']['edge_id']: f for f in roads['features']}
        if set(actual) != {str(e.edge_id) for e in entry.edges}:
            continue
        def matches(edge):
            row = actual[str(edge.edge_id)]
            p = row['properties']
            coords = row['geometry']['coordinates']
            return (p['from_node_id'],p['to_node_id'],p['length_m']) == (str(edge.from_node),str(edge.to_node),edge.distance_m) and edge.geometry is not None and len(coords)==len(edge.geometry) and all(
                abs(a-c)<1e-8 and abs(b-d)<1e-8 for (a,b),(c,d) in zip(coords,edge.geometry))
        if all(matches(e) for e in entry.edges):
            return name
    return None


@router.get('/mvp', response_model=MvpResponse)
def mvp(request: Request, period_start: date, period_end: date,
        run_id: int = Query(ge=1,le=9223372036854775807),
        freight_release_id: int = Query(ge=1,le=9223372036854775807),
        assignment_version: str = Query(min_length=1,max_length=200)):
    if period_end <= period_start or not assignment_version.strip():
        raise HTTPException(422, 'Invalid period or assignment version')
    if not db.is_configured():
        raise HTTPException(503, 'Database is not configured')
    try:
        result = snapshot(run_id, freight_release_id, assignment_version, period_start, period_end)
        result['context']['routing_data_pack'] = None
        return MvpResponse.model_validate(result)
    except LookupError:
        raise HTTPException(404, 'Unknown analytics context') from None
    except Exception:
        raise HTTPException(503, 'MVP analytics unavailable') from None
