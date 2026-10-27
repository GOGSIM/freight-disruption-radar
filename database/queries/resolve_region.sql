PREPARE resolve_region(text, text, text) AS
SELECT r.id, r.country_id, r.coding_scheme, r.code, r.name
FROM core.regions r
JOIN core.countries c ON c.id = r.country_id
WHERE c.code = $1 AND r.coding_scheme = $2 AND r.code = $3;
