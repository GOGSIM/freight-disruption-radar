from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


SCHEMAS = ['meta', 'core', 'analytics', 'ml']
ROOT = Path(__file__).resolve().parents[1]


def catalog(connection):
    connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
    revision = connection.execute('SELECT version_num FROM public.alembic_version').fetchall()
    relations = connection.execute(
        "SELECT n.nspname AS schema,c.relname AS name,c.relkind AS kind "
        "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
        "WHERE n.nspname=ANY(%s) AND c.relkind IN ('r','p','v','m') ORDER BY 1,2",
        (SCHEMAS,),
    ).fetchall()
    for relation in relations:
        qualified = f"{relation['schema']}.{relation['name']}"
        relation['columns'] = connection.execute(
            "SELECT a.attname AS name,format_type(a.atttypid,a.atttypmod) AS type, "
            "a.attnotnull AS not_null,pg_get_expr(d.adbin,d.adrelid) AS default_expr "
            "FROM pg_attribute a LEFT JOIN pg_attrdef d "
            "ON d.adrelid=a.attrelid AND d.adnum=a.attnum "
            "WHERE a.attrelid=%s::regclass AND a.attnum>0 AND NOT a.attisdropped "
            "ORDER BY a.attnum", (qualified,),
        ).fetchall()
        relation['constraints'] = connection.execute(
            "SELECT conname AS name,contype AS kind,pg_get_constraintdef(oid) AS definition, "
            "CASE WHEN contype='f' THEN confrelid::regclass::text END AS target, "
            "CASE WHEN contype='f' THEN EXISTS (SELECT 1 FROM pg_attribute "
            "WHERE attrelid=c.conrelid AND attnum=ANY(c.conkey) AND NOT attnotnull) END AS optional, "
            "ARRAY(SELECT attname FROM pg_attribute WHERE attrelid=c.conrelid "
            "AND attnum=ANY(c.conkey) ORDER BY attnum) AS columns, "
            "EXISTS (SELECT 1 FROM pg_constraint u WHERE u.conrelid=c.conrelid "
            "AND u.contype IN ('p','u') AND u.conkey <@ c.conkey) AS unique_child "
            "FROM pg_constraint c WHERE conrelid=%s::regclass ORDER BY conname",
            (qualified,),
        ).fetchall()
        relation['indexes'] = connection.execute(
            'SELECT indexname AS name,indexdef AS definition FROM pg_indexes '
            'WHERE schemaname=%s AND tablename=%s ORDER BY indexname',
            (relation['schema'], relation['name']),
        ).fetchall()
        relation['triggers'] = connection.execute(
            'SELECT tgname AS name,pg_get_triggerdef(oid) AS definition FROM pg_trigger '
            'WHERE tgrelid=%s::regclass AND NOT tgisinternal ORDER BY tgname',
            (qualified,),
        ).fetchall()
        if relation['kind'] in ('m', 'v'):
            relation['view_sql'] = connection.execute(
                'SELECT pg_get_viewdef(%s::regclass,true) AS sql', (qualified,),
            ).fetchone()['sql']
    functions = connection.execute(
        "SELECT n.nspname AS schema,p.proname AS name, "
        "pg_get_function_identity_arguments(p.oid) AS arguments, "
        "pg_get_function_result(p.oid) AS result,pg_get_functiondef(p.oid) AS definition "
        "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname=ANY(%s) AND p.prokind='f' ORDER BY 1,2,3", (SCHEMAS,),
    ).fetchall()
    return {'revisions': sorted(row['version_num'] for row in revision),
            'schemas': SCHEMAS, 'relations': relations, 'functions': functions}


def cell(value):
    return str(value if value is not None else '—').replace('|', '&#124;').replace('\n', ' ')


def render(snapshot):
    lines = ['# Словарь установленной БД — Week 15', '',
             'Автоматически получен из PostgreSQL после Alembic upgrade head.', '',
             'Revision: `' + ', '.join(snapshot['revisions']) + '`.', '',
             'Область: meta/core/analytics/ml. Демонстрационная схема app и объекты PostGIS '
             'не входят в доменную модель. Семантика и единицы: [руководство](week-15-database.md).', '',
             'Для views NOT NULL отражает каталог, а не гарантию отсутствия NULL в результате.', '']
    diagram = ['erDiagram']
    for relation in snapshot['relations']:
        name = f"{relation['schema']}.{relation['name']}"
        node = name.replace('.', '_')
        lines += [f'## {name}', '', f"Тип: `{relation['kind']}` (r — table, m — materialized view, v — view).", '',
                  '| Поле | SQL type | NOT NULL | Default |', '|---|---|---|---|']
        diagram += [f'    {node} {{']
        for column in relation['columns']:
            lines.append('| ' + ' | '.join(cell(value) for value in (
                column['name'], column['type'], column['not_null'], column['default_expr'])) + ' |')
            keys = [label for kind, label in [('p', 'PK'), ('f', 'FK')]
                    if any(item['kind'] == kind and column['name'] in item['columns']
                           for item in relation['constraints'])]
            sql_type = column['type'].split('(')[0].replace(' ', '_').replace('[]', '_array')
            suffix = ' ' + ','.join(keys) if keys else ''
            diagram.append(f"        {sql_type} {column['name']}{suffix}")
        diagram += ['    }']
        for group in ('constraints', 'indexes', 'triggers'):
            lines += ['', f'### {group}', '']
            if not relation[group]:
                lines.append('Нет.')
            for item in relation[group]:
                lines += [f"**{item['name']}**", '', '```sql', item['definition'], '```', '']
                if group == 'constraints' and item['kind'] == 'f':
                    target = item['target'].replace('.', '_')
                    cardinality = '|o' if item['optional'] else '||'
                    children = 'o|' if item['unique_child'] else 'o{'
                    diagram.append(f'    {target} {cardinality}..{children} {node} : "{item["name"]}"')
        if 'view_sql' in relation:
            lines += ['', '### View SQL', '', '```sql', relation['view_sql'].rstrip(), '```', '']
    lines += ['', '## Functions', '']
    for function in snapshot['functions']:
        lines += [f"- `{function['schema']}.{function['name']}({function['arguments']})` → `{function['result']}`"]
    return '\n'.join(lines) + '\n', '\n'.join(diagram) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    with psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row) as connection:
        snapshot = catalog(connection)
    dictionary, diagram = render(snapshot)
    files = {
        ROOT / 'database/docs/week-15-schema.json': json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n',
        ROOT / 'database/docs/week-15-data-dictionary.md': dictionary,
        ROOT / 'docs/er/er-week-15.mmd': diagram,
        ROOT / 'docs/er/week-15.md': '# ER установленной схемы — Week 15\n\n'
        'Сгенерировано из FK мигрированной БД; составные ключи и типы полей раскрыты '
        'в [словаре](../../database/docs/week-15-data-dictionary.md). '
        'PK/FK обозначают участие в ключе; параметры SQL type даны в словаре. Связи показывают FK, '
        'а не связи по JSON или логические joins. Материализованное представление '
        'не имеет FK; его SQL приведён в словаре.\n\n```mermaid\n' + diagram + '```\n',
    }
    for path, content in files.items():
        if args.check:
            if not path.exists() or path.read_text(encoding='utf-8') != content:
                raise SystemExit(f'Schema documentation differs: {path.relative_to(ROOT)}')
        else:
            path.write_text(content, encoding='utf-8', newline='\n')
    print(f"Schema docs: {len(snapshot['relations'])} relations, {len(snapshot['functions'])} functions; OK")


if __name__ == '__main__':
    main()
