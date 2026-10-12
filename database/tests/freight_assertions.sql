-- W2 assertions provide pg_temp.expect_failure and synthetic reference records.
-- Fail immediately if the W2 fixture no longer matches the ETL release-key contract.
DO $$ BEGIN
    IF (SELECT count(*) FROM meta.dataset_releases r
        JOIN meta.data_sources s ON s.id = r.source_id
        WHERE s.code = 'w2-test-source' AND r.provenance_kind = 'synthetic'
          AND r.synthetic_key = '["dev-mini","1","synthetic",[["synthetic","local-v1"]]]') <> 1 THEN
        RAISE EXCEPTION 'Expected exactly one W2 synthetic release using the FAF release-key format';
    END IF;
END $$;

INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
SELECT r.id, 'w3-west', 'West', ST_GeomFromText('MULTIPOLYGON(((0 0,1 0,1 1,0 1,0 0)))',4326)
FROM meta.dataset_releases r JOIN meta.data_sources s ON s.id = r.source_id
WHERE s.code = 'w2-test-source' AND r.provenance_kind = 'synthetic' AND r.synthetic_key='["dev-mini","1","synthetic",[["synthetic","local-v1"]]]';
INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
SELECT source_release_id, 'w3-east', 'East', ST_Translate(geom,2,0)
FROM core.freight_zones WHERE source_record_id='w3-west';
INSERT INTO core.commodity_mappings(source_release_id,coding_scheme,source_code,commodity_id)
SELECT z.source_release_id, 'w3-test', '01', c.id
FROM core.freight_zones z CROSS JOIN core.commodities c
WHERE z.source_record_id='w3-west' AND c.code='w2-test';
INSERT INTO core.freight_flows(source_release_id,source_record_id,origin_zone_id,destination_zone_id,
    commodity_id,transport_mode_id,period_start,period_end,tonnage,monetary_value,currency_code,price_basis)
SELECT z.source_release_id, 'w3-known', z.id, z.id, c.id, m.id,
    '2017-01-01', '2018-01-01', 100, 200, 'USD', 'constant-2017'
FROM core.freight_zones z CROSS JOIN core.commodities c CROSS JOIN core.transport_modes m
WHERE z.source_record_id='w3-west' AND c.code='w2-test' AND m.code='w2-test-road';
-- Same-zone flow, zero tonnage and completely unknown monetary value are valid.
INSERT INTO core.freight_flows(source_release_id,source_record_id,origin_zone_id,destination_zone_id,
    commodity_id,transport_mode_id,period_start,period_end,tonnage)
SELECT source_release_id, 'w3-unknown', origin_zone_id, destination_zone_id,
    commodity_id,transport_mode_id,period_start,period_end,0
FROM core.freight_flows WHERE source_record_id='w3-known';

SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET tonnage=-1$case$, '23514', 'ck_freight_flows_tonnage');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET tonnage='NaN'$case$, '23514', 'ck_freight_flows_tonnage');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET tonnage='Infinity'$case$, '23514', 'ck_freight_flows_tonnage');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET period_end=period_start$case$, '23514', 'ck_freight_flows_period');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET period_end='infinity'$case$, '23514', 'ck_freight_flows_period');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET monetary_value=-1 WHERE source_record_id='w3-known'$case$, '23514', 'ck_freight_flows_value');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET monetary_value='NaN' WHERE source_record_id='w3-known'$case$, '23514', 'ck_freight_flows_value');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET currency_code=NULL WHERE source_record_id='w3-known'$case$, '23514', 'ck_freight_flows_value_metadata');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET monetary_value=NULL WHERE source_record_id='w3-known'$case$, '23514', 'ck_freight_flows_value_metadata');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET currency_code='usd' WHERE source_record_id='w3-known'$case$, '23514', 'ck_freight_flows_value_metadata');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET source_record_id='w3-known' WHERE source_record_id='w3-unknown'$case$, '23505', 'uq_freight_flows_release_record');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET origin_zone_id=-999$case$, '23503', 'freight_flows_origin_zone_id_fkey');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET destination_zone_id=-999$case$, '23503', 'freight_flows_destination_zone_id_fkey');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET commodity_id=-999$case$, '23503', 'freight_flows_commodity_id_fkey');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET transport_mode_id=-999$case$, '23503', 'freight_flows_transport_mode_id_fkey');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_flows SET source_release_id=-999$case$, '23503', 'freight_flows_source_release_id_fkey');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_zones SET geom=ST_GeomFromText('MULTIPOLYGON EMPTY',4326)$case$, '23514', 'ck_freight_zones_geom');
SELECT pg_temp.expect_failure($case$UPDATE core.freight_zones SET geom=ST_GeomFromText('MULTIPOLYGON(((0 0,1 1,1 0,0 1,0 0)))',4326)$case$, '23514', 'ck_freight_zones_geom');
SELECT pg_temp.expect_failure($case$UPDATE core.commodity_mappings SET commodity_id=-999$case$, '23503', 'commodity_mappings_commodity_id_fkey');
SELECT pg_temp.expect_failure($case$INSERT INTO core.commodity_mappings(source_release_id,coding_scheme,source_code,commodity_id) SELECT source_release_id,coding_scheme,source_code,commodity_id FROM core.commodity_mappings$case$, '23505', 'uq_commodity_mappings_release_scheme_code');

-- Exercise the actual prepared aggregation, including filters and empty results.
\ir ../queries/freight_summary.sql
DO $$
DECLARE r record; summary record; groups integer := 0; amount numeric := 0;
BEGIN
    SELECT * INTO STRICT r FROM core.freight_flows WHERE source_record_id='w3-known';
    FOR summary IN EXECUTE format('EXECUTE freight_summary(%s, %L, %L, NULL, NULL, NULL, NULL)',
        r.source_release_id,r.period_start,r.period_end) LOOP
        groups := groups + 1;
        amount := amount + summary.total_tonnage;
        IF summary.currency_code IS NULL AND summary.total_monetary_value IS NOT NULL THEN
            RAISE EXCEPTION 'Unknown value became a number';
        END IF;
    END LOOP;
    IF groups <> 2 OR amount <> 100 THEN RAISE EXCEPTION 'Incorrect grouping or totals'; END IF;
    FOR summary IN EXECUTE format('EXECUTE freight_summary(%s, %L, %L, -999, NULL, NULL, NULL)',
        r.source_release_id,r.period_start,r.period_end) LOOP
        RAISE EXCEPTION 'Commodity filter ignored';
    END LOOP;
END $$;
DEALLOCATE freight_summary;
SELECT 'PASS: freight positives, 20 unique rejection scenarios and summary checks' AS result;
