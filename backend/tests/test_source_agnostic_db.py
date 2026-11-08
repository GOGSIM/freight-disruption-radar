import os
from pathlib import Path
from uuid import uuid4

import pytest

psycopg = pytest.importorskip('psycopg')
from psycopg.rows import dict_row

pytestmark = pytest.mark.skipif(not os.environ.get('DATABASE_URL'), reason='Requires disposable migrated DB')
ROOT = Path(__file__).parents[2]


@pytest.fixture
def db():
    url = os.environ['DATABASE_URL'].replace('postgresql+psycopg://', 'postgresql://', 1)
    with psycopg.connect(url, row_factory=dict_row, cursor_factory=psycopg.ClientCursor) as conn:
        try:
            label = 'w9-' + uuid4().hex
            source = conn.execute('INSERT INTO meta.data_sources(code,name) VALUES (%s,%s) RETURNING id', (label,label)).fetchone()['id']
            releases = [conn.execute('''INSERT INTO meta.dataset_releases
                (source_id,provenance_kind,upstream_version,synthetic_key,spatial_scope,temporal_scope,schema_version)
                VALUES (%s,'synthetic',%s,%s,'international-test','2026','w9-test') RETURNING id''',
                (source, str(i), label + str(i))).fetchone()['id'] for i in range(2)]
            commodities = [conn.execute('INSERT INTO core.commodities(code,name) VALUES (%s,%s) RETURNING id',
                            (label+str(i),label)).fetchone()['id'] for i in range(2)]
            yield conn, releases, commodities
        finally:
            conn.rollback()


def prepare(conn, name):
    conn.execute((ROOT / 'database/queries' / (name + '.sql')).read_text())


def test_region_identity_includes_country_scheme_and_string_code(db):
    conn, _, _ = db
    country_ids = [conn.execute('''INSERT INTO core.countries(code,name) VALUES (%s,%s)
        ON CONFLICT (code) DO UPDATE SET name=EXCLUDED.name RETURNING id''', (code,code)).fetchone()['id'] for code in ('NL','DE')]
    scheme = 'test-' + uuid4().hex
    ids = []
    for country, version, code in [(country_ids[0],scheme,'01'), (country_ids[1],scheme,'01'),
                                   (country_ids[0],scheme+'-v2','01'), (country_ids[0],scheme,'1')]:
        ids.append(conn.execute('INSERT INTO core.regions(country_id,coding_scheme,code,name) VALUES (%s,%s,%s,%s) RETURNING id',
                               (country,version,code,'Synthetic')).fetchone()['id'])
    prepare(conn,'resolve_region')
    assert conn.execute('EXECUTE resolve_region(%s,%s,%s)', ('NL',scheme,'01')).fetchone()['id'] == ids[0]
    assert conn.execute('EXECUTE resolve_region(%s,%s,%s)', ('DE',scheme,'01')).fetchone()['id'] == ids[1]
    assert conn.execute('EXECUTE resolve_region(%s,%s,%s)', ('NL',scheme+'-v2','01')).fetchone()['id'] == ids[2]
    assert conn.execute('EXECUTE resolve_region(%s,%s,%s)', ('NL',scheme,'1')).fetchone()['id'] == ids[3]
    assert conn.execute('EXECUTE resolve_region(%s,%s,%s)', ('NL',scheme,'missing')).fetchall() == []
    with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
        conn.execute('INSERT INTO core.regions(country_id,coding_scheme,code,name) VALUES (%s,%s,%s,%s)', (country_ids[0],scheme,'01','Duplicate'))


def test_commodity_lookup_never_crosses_release_or_scheme(db):
    conn, releases, commodities = db
    for release, scheme, code, commodity in [(releases[0],'test-a-v1','01',commodities[0]),
            (releases[0],'test-b-v1','01',commodities[1]), (releases[1],'test-a-v1','01',commodities[1]),
            (releases[0],'test-a-v1','02',commodities[0])]:
        conn.execute('INSERT INTO core.commodity_mappings(source_release_id,coding_scheme,source_code,commodity_id) VALUES (%s,%s,%s,%s)', (release,scheme,code,commodity))
    prepare(conn,'resolve_commodity')
    for release, scheme, expected in [(releases[0],'test-a-v1',commodities[0]), (releases[0],'test-b-v1',commodities[1]), (releases[1],'test-a-v1',commodities[1])]:
        rows=conn.execute('EXECUTE resolve_commodity(%s,%s,%s)',(release,scheme,'01')).fetchall()
        assert [r['commodity_id'] for r in rows] == [expected]
    for code in ('1','unknown'):
        assert conn.execute('EXECUTE resolve_commodity(%s,%s,%s)',(releases[0],'test-a-v1',code)).fetchall() == []
    with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
        conn.execute('INSERT INTO core.commodity_mappings(source_release_id,coding_scheme,source_code,commodity_id) VALUES (%s,%s,%s,%s)',(releases[0],'test-a-v1','01',commodities[1]))


def test_international_flows_keep_unknown_zero_and_currency_groups(db):
    conn, releases, commodities = db
    zone=conn.execute('''INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
        VALUES (%s,'001','Synthetic European zone',ST_GeomFromText('MULTIPOLYGON(((4 51,5 51,5 52,4 52,4 51)))',4326)) RETURNING id''',(releases[0],)).fetchone()['id']
    mode=conn.execute("SELECT id FROM core.transport_modes WHERE code='road'").fetchone()['id']
    statement='''INSERT INTO core.freight_flows(source_release_id,source_record_id,origin_zone_id,destination_zone_id,
        commodity_id,transport_mode_id,period_start,period_end,tonnage,monetary_value,currency_code,price_basis)
        VALUES (%s,%s,%s,%s,%s,%s,'2026-01-01','2027-01-01',10,%s,%s,%s)'''
    def insert(key, value, currency, basis):
        conn.execute(statement,(releases[0],key,zone,zone,commodities[0],mode,value,currency,basis))
    for row in [('unknown',None,None,None),('zero',0,'EUR','current-2026'),('known',20,'EUR','current-2026'),
                ('usd',30,'USD','current-2026'),('constant',40,'EUR','constant-2020')]:
        insert(*row)
    prepare(conn,'freight_summary')
    rows=conn.execute("EXECUTE freight_summary(%s,'2026-01-01','2027-01-01',NULL,NULL,NULL,NULL)",(releases[0],)).fetchall()
    groups={(r['currency_code'],r['price_basis']):r for r in rows}
    assert len(groups)==4
    assert groups[(None,None)]['total_monetary_value'] is None
    assert groups[(None,None)]['valued_flow_count']==0
    assert groups[('EUR','current-2026')]['total_monetary_value']==20
    assert groups[('EUR','current-2026')]['valued_flow_count']==2
    assert sum(r['total_tonnage'] for r in rows)==50
    for row in [('partial',None,'EUR','current-2026'),('missing',1,None,None),('negative',-1,'EUR','current-2026')]:
        with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
            insert(*row)
