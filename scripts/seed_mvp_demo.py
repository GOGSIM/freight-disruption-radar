import argparse
import csv
from datetime import date
import json
from pathlib import Path

from backend.app import db
from etl.providers.hazards import HazardProvider
from etl.providers.road_graph import load_road_graph_snapshot
from scripts.assign_od_routes import assign_routes


ROOT=Path(__file__).resolve().parents[1]


def seed(period_start,period_end):
    if period_end<=period_start:
        raise ValueError('Period end must be after start')
    folder=ROOT/'data/sample/dev-mini'
    graph=load_road_graph_snapshot(folder/'manifest.yaml')
    zones=json.loads((folder/'freight_zones.geojson').read_text())['features']
    with (folder/'freight_flows.csv').open() as stream:
        flows=list(csv.DictReader(stream))
    provider=HazardProvider(folder/'manifest.yaml')
    raw=provider.extract()
    if not provider.validate(raw).ok:
        raise ValueError('Invalid hazard fixtures')
    hazards=provider.normalize(raw)
    with db.connect() as conn:
        conn.execute('LOCK TABLE meta.dataset_releases, core.road_nodes, core.freight_flows IN ACCESS EXCLUSIVE MODE')
        if conn.execute('SELECT EXISTS(SELECT 1 FROM meta.dataset_releases) AS populated').fetchone()['populated']:
            raise ValueError('Demo seed requires a newly migrated empty database')
        source=conn.execute("INSERT INTO meta.data_sources(code,name) VALUES ('w8-dev-mini','Synthetic dev-mini MVP') RETURNING id").fetchone()['id']
        conn.execute('''INSERT INTO meta.dataset_releases(id,source_id,provenance_kind,upstream_version,synthetic_key,spatial_scope,temporal_scope,schema_version)
            VALUES (%s,%s,'synthetic','local-v1','w8-dev-mini-v1','bootstrap-only',%s,'mvp-demo-v1')''',
            (graph.network_release_id,source,f'{period_start}/{period_end}'))
        conn.execute("SELECT setval(pg_get_serial_sequence('meta.dataset_releases','id'),(SELECT max(id) FROM meta.dataset_releases))")
        for n in graph.nodes:
            conn.execute('INSERT INTO core.road_nodes(id,network_release_id,graph_version,source_record_id,geom) VALUES (%s,%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326))',
                         (n.node_id,graph.network_release_id,graph.graph_version,str(n.node_id),n.lon,n.lat))
        for e in graph.edges:
            geometry=json.dumps({'type':'LineString','coordinates':e.geometry})
            conn.execute('''INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,from_node_id,to_node_id,road_class,length_m,geom)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,ST_SetSRID(ST_GeomFromGeoJSON(%s),4326))''',
                (e.edge_id,graph.network_release_id,graph.graph_version,str(e.edge_id),e.from_node,e.to_node,e.road_class,e.distance_m,geometry))
        zone_ids={}
        for z in zones:
            key=z['properties']['id']
            zone_ids[key]=conn.execute('''INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
                VALUES (%s,%s,%s,ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326))) RETURNING id''',
                (graph.network_release_id,key,z['properties']['name'],json.dumps(z['geometry']))).fetchone()['id']
            conn.execute('''INSERT INTO core.zone_connectors(zone_id,network_release_id,graph_version,road_node_id,method,connector_distance_m,status,validated)
                SELECT z.id,n.network_release_id,n.graph_version,n.id,'point_on_surface_nearest',ST_Distance(n.geom::geography,ST_PointOnSurface(z.geom)::geography),'resolved',true
                FROM core.freight_zones z CROSS JOIN core.road_nodes n WHERE z.id=%s
                ORDER BY n.geom <-> ST_PointOnSurface(z.geom),n.id LIMIT 1''',(zone_ids[key],))
        for code in sorted({f['commodity_code'] for f in flows}):
            conn.execute('INSERT INTO core.commodities(code,name) VALUES (%s,%s)',(code.lower(),code))
        for f in flows:
            conn.execute('''INSERT INTO core.freight_flows(source_release_id,source_record_id,origin_zone_id,destination_zone_id,commodity_id,transport_mode_id,period_start,period_end,tonnage)
                SELECT %s,%s,%s,%s,c.id,m.id,%s,%s,%s FROM core.commodities c CROSS JOIN core.transport_modes m WHERE c.code=%s AND m.code='road' ''',
                (graph.network_release_id,f['flow_id'],zone_ids[f['origin_zone']],zone_ids[f['destination_zone']],period_start,period_end,f['weight_tons'],f['commodity_code'].lower()))
        for h in hazards:
            kind=conn.execute('''INSERT INTO core.hazard_types(code,name) VALUES (%s,%s)
                ON CONFLICT(code) DO UPDATE SET name=EXCLUDED.name RETURNING id''',(h.type,h.type)).fetchone()['id']
            hazard=conn.execute('''INSERT INTO core.hazard_events(source_release_id,source_record_id,hazard_type_id,start_at,end_at,severity)
                VALUES (%s,%s,%s,%s,%s,%s) RETURNING id''',(graph.network_release_id,h.id,kind,h.start_at,h.end_at,h.severity)).fetchone()['id']
            conn.execute('''INSERT INTO core.hazard_geometries(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence)
                VALUES (%s,'fixture',%s,ST_SetSRID(ST_GeomFromGeoJSON(%s),4326),%s,%s)''',
                (hazard,graph.network_release_id,json.dumps(h.geometry),h.geometry_method,h.confidence))
            conn.execute("SELECT analytics.refresh_impacts(%s,%s,%s,'intersects-v1','intersects',0)",(hazard,graph.network_release_id,graph.graph_version))
        assign_routes(graph.network_release_id,graph.graph_version,'baseline-v1',graph.network_release_id,connection=conn)
    return {'release_id':graph.network_release_id,'graph_version':graph.graph_version,'flows':len(flows),'hazards':len(hazards)}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--period-start',type=date.fromisoformat,required=True)
    parser.add_argument('--period-end',type=date.fromisoformat,required=True)
    args=parser.parse_args()
    print(json.dumps(seed(args.period_start,args.period_end)))
