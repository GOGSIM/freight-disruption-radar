PREPARE resolve_commodity(bigint, text, text) AS
SELECT m.commodity_id, c.code, c.name
FROM core.commodity_mappings m
JOIN core.commodities c ON c.id = m.commodity_id
WHERE m.source_release_id = $1 AND m.coding_scheme = $2 AND m.source_code = $3;
