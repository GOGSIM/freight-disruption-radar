-- Оба файла запуска открывают транзакцию. В конце тестовые записи откатываются.
CREATE FUNCTION pg_temp.expect_failure(statement text, wanted_state text, wanted_constraint text)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE actual_state text; actual_constraint text;
BEGIN
    BEGIN
        EXECUTE statement;
    EXCEPTION WHEN OTHERS THEN
        GET STACKED DIAGNOSTICS actual_state = RETURNED_SQLSTATE,
            actual_constraint = CONSTRAINT_NAME;
        -- RESTRICT deletes report foreign_key_violation on PostgreSQL 16
        -- and restrict_violation on PostgreSQL 18. Keep the exact FK check.
        IF (actual_state = wanted_state
            OR (wanted_state = '23001' AND actual_state = '23503'))
            AND actual_constraint = wanted_constraint THEN
            RETURN;
        END IF;
        RAISE EXCEPTION 'Unexpected failure: % / %, expected % / %',
            actual_state, actual_constraint, wanted_state, wanted_constraint;
    END;
    RAISE EXCEPTION 'Expected failure did not occur: %', statement;
END;
$$;

INSERT INTO meta.data_sources(code,name) VALUES ('w2-test-source','W2 test');
INSERT INTO core.countries(code,name) VALUES ('ZZ','Synthetic test country'), ('ZY','Other test country');
INSERT INTO core.regions(country_id,coding_scheme,code,name)
    SELECT id,'w2-v1','01','Region' FROM core.countries WHERE code IN ('ZZ','ZY');
INSERT INTO core.regions(country_id,coding_scheme,code,name)
    SELECT id,'w2-v2','01','Other classification' FROM core.countries WHERE code='ZZ';
INSERT INTO core.commodities(code,name) VALUES ('w2-test','Test commodity');
INSERT INTO core.transport_modes(id,code,name) VALUES (900001,'w2-test-road','Test road');

-- Для dev-mini сведения об источнике могут быть NULL. Ключ и версию формата задаёт загрузчик.
INSERT INTO meta.dataset_releases(source_id,provenance_kind,upstream_version,synthetic_key,
    spatial_scope,temporal_scope,schema_version)
SELECT id,'synthetic','local-v1','["dev-mini","1","synthetic",[["synthetic","local-v1"]]]',
    'bootstrap-only','bootstrap-only','dev-mini-loader-v1'
FROM meta.data_sources WHERE code='w2-test-source';

INSERT INTO meta.dataset_releases(source_id,provenance_kind,upstream_version,
    retrieved_at,source_url,sha256,file_size,spatial_scope,temporal_scope,schema_version)
SELECT id,'external','v1','2026-09-26T12:00:00Z','https://example.invalid/test',
    repeat('a',64),0,'test','test','test-v1'
FROM meta.data_sources WHERE code='w2-test-source';
-- Другой checksum той же версии: такую запись можно добавить.
INSERT INTO meta.dataset_releases(source_id,provenance_kind,upstream_version,
    retrieved_at,source_url,sha256,file_size,spatial_scope,temporal_scope,schema_version)
SELECT id,'external','v1','2026-09-26T12:00:00Z','https://example.invalid/test',
    repeat('b',64),1,'test','test','test-v1'
FROM meta.data_sources WHERE code='w2-test-source';

DO $$ BEGIN
    IF (SELECT count(*) FROM meta.dataset_releases r JOIN meta.data_sources s
        ON s.id=r.source_id WHERE s.code='w2-test-source') <> 3 THEN
        RAISE EXCEPTION 'Positive release cases missing';
    END IF;
    IF (SELECT count(*) FROM core.regions r JOIN core.countries c
        ON c.id=r.country_id WHERE c.code IN ('ZZ','ZY')) <> 3 THEN
        RAISE EXCEPTION 'Composite region key rejects valid scope';
    END IF;
END $$;

SELECT pg_temp.expect_failure($case$INSERT INTO meta.data_sources(code,name) VALUES ('w2-test-source','Duplicate')$case$, '23505', 'uq_data_sources_code');

SELECT pg_temp.expect_failure($case$INSERT INTO meta.data_sources(code,name) VALUES ('UPPER','Upper')$case$, '23514', 'ck_data_sources_code_lower');

SELECT pg_temp.expect_failure($case$INSERT INTO core.countries(code,name) VALUES ('USA','Bad format')$case$, '23514', 'ck_countries_code_iso2');

SELECT pg_temp.expect_failure($case$INSERT INTO core.countries(code,name) VALUES ('ZZ','Duplicate')$case$, '23505', 'uq_countries_code');

SELECT pg_temp.expect_failure($case$INSERT INTO core.regions(country_id,coding_scheme,code,name) SELECT id,'w2-v1','01','Duplicate' FROM core.countries WHERE code='ZZ'$case$, '23505', 'uq_regions_country_scheme_code');

SELECT pg_temp.expect_failure($case$INSERT INTO core.regions(country_id,coding_scheme,code,name) VALUES (-999,'test','01','Orphan')$case$, '23503', 'fk_regions_country_id_countries');

SELECT pg_temp.expect_failure($case$DELETE FROM core.countries WHERE code='ZZ'$case$, '23001', 'fk_regions_country_id_countries');


SELECT pg_temp.expect_failure($case$INSERT INTO core.commodities(code,name) VALUES ('w2-test','Duplicate')$case$, '23505', 'uq_commodities_code');

SELECT pg_temp.expect_failure($case$INSERT INTO core.commodities(code,name) VALUES ('w2-blank','   ')$case$, '23514', 'ck_commodities_name_nonblank');

SELECT pg_temp.expect_failure($case$INSERT INTO core.transport_modes(id,code,name) VALUES (900002,'w2-test-road','Duplicate')$case$, '23505', 'uq_transport_modes_code');

SELECT pg_temp.expect_failure($case$INSERT INTO core.transport_modes(id,code,name) VALUES (900003,'w2-blank','   ')$case$, '23514', 'ck_transport_modes_name_nonblank');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET source_id=-999 WHERE provenance_kind='synthetic'$case$, '23503', 'fk_dataset_releases_source_id_data_sources');

SELECT pg_temp.expect_failure($case$DELETE FROM meta.data_sources WHERE code='w2-test-source'$case$, '23001', 'fk_dataset_releases_source_id_data_sources');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET retrieved_at=NULL WHERE provenance_kind='external'$case$, '23514', 'ck_dataset_releases_external_provenance');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET source_url=NULL WHERE provenance_kind='external'$case$, '23514', 'ck_dataset_releases_external_provenance');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET sha256=NULL,file_size=NULL WHERE provenance_kind='external'$case$, '23514', 'ck_dataset_releases_external_provenance');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET synthetic_key=NULL WHERE provenance_kind='synthetic'$case$, '23514', 'ck_dataset_releases_synthetic_key');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET synthetic_key='  ' WHERE provenance_kind='synthetic'$case$, '23514', 'ck_dataset_releases_synthetic_key');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET provenance_kind='unknown' WHERE provenance_kind='synthetic'$case$, '23514', 'ck_dataset_releases_kind');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET file_size=0 WHERE provenance_kind='synthetic'$case$, '23514', 'ck_dataset_releases_artifact_pair');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET sha256=repeat('a',64),file_size=-1 WHERE provenance_kind='synthetic'$case$, '23514', 'ck_dataset_releases_file_size');

SELECT pg_temp.expect_failure($case$UPDATE meta.dataset_releases SET sha256='bad',file_size=1 WHERE provenance_kind='synthetic'$case$, '23514', 'ck_dataset_releases_sha256');


SELECT pg_temp.expect_failure($case$INSERT INTO meta.dataset_releases(source_id,provenance_kind,upstream_version,synthetic_key,retrieved_at,source_url,sha256,file_size,spatial_scope,temporal_scope,schema_version) SELECT source_id,provenance_kind,upstream_version,synthetic_key,retrieved_at,source_url,sha256,file_size,spatial_scope,temporal_scope,schema_version FROM meta.dataset_releases WHERE provenance_kind='synthetic'$case$, '23505', 'uq_dataset_releases_identity');


SELECT 'PASS: positive cases and 23 unique rejection scenarios' AS result;
