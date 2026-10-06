-- Reference prepared query. Parameters use database IDs, never raw source codes.
-- Select one exact release/period; NULL dimension parameters mean all values.
-- Value groups stay separate: unknown value is NULL, never fabricated zero.
PREPARE freight_summary(bigint, date, date, bigint, bigint, bigint, bigint) AS
SELECT f.commodity_id, c.code, c.name, f.currency_code, f.price_basis,
       count(*) AS flow_count, sum(f.tonnage) AS total_tonnage,
       sum(f.monetary_value) AS total_monetary_value,
       count(f.monetary_value) AS valued_flow_count
FROM core.freight_flows f
JOIN core.commodities c ON c.id = f.commodity_id
WHERE f.source_release_id = $1
  AND f.period_start = $2 AND f.period_end = $3
  AND ($4 IS NULL OR f.commodity_id = $4)
  AND ($5 IS NULL OR f.transport_mode_id = $5)
  AND ($6 IS NULL OR f.origin_zone_id = $6)
  AND ($7 IS NULL OR f.destination_zone_id = $7)
GROUP BY f.commodity_id, c.code, c.name, f.currency_code, f.price_basis
ORDER BY total_tonnage DESC, c.code, f.currency_code, f.price_basis;
