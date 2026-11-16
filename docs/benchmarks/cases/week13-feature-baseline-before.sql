
/* risk-feature-baseline */
select m.edge_id, sum(m.tonnage)::double precision as baseline_tonnage,
       count(distinct m.commodity_id)::int as commodity_count,
       max(m.freight_release_id) as freight_release_id,
       max(m.period_end) as period_end,
       (
         select sum(f.monetary_value)::double precision
         from (select distinct assignment_id, edge_id from analytics.od_route_edges) re
         join analytics.od_route_assignments a on a.id=re.assignment_id and a.status='ok'
         join core.freight_flows f on f.origin_zone_id=a.origin_zone_id
             and f.destination_zone_id=a.destination_zone_id
         join core.transport_modes mode on mode.id=f.transport_mode_id and mode.code='road'
         where re.edge_id=m.edge_id and a.network_release_id=%s
           and a.graph_version=%s and a.assignment_version='dev-mini-shortest-v1'
           and f.source_release_id=m.freight_release_id
           and f.period_start='2025-01-01' and f.period_end='2026-01-01'
       ) as baseline_value_usd
from analytics.mv_edge_freight_load m
join meta.dataset_releases freight_release on freight_release.id=m.freight_release_id
where m.network_release_id=%s and m.graph_version=%s
  and m.assignment_version='dev-mini-shortest-v1'
  and freight_release.synthetic_key='dev-mini-freight-v1'
  and m.period_start='2025-01-01' and m.period_end='2026-01-01'
group by m.edge_id, m.freight_release_id
