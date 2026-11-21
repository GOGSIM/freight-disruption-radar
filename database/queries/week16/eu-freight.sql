SELECT c.code,sum(f.tonnage)::double precision AS tonnage,count(*) AS flow_count,
       count(f.monetary_value) AS valued_flows
FROM core.freight_flows f JOIN core.commodities c ON c.id=f.commodity_id
JOIN core.transport_modes m ON m.id=f.transport_mode_id AND m.code='road'
WHERE f.source_release_id=%(freight_release_id)s
  AND f.period_start='2024-01-01' AND f.period_end='2025-01-01'
GROUP BY c.code ORDER BY c.code;
