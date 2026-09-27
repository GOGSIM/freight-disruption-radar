# W2 — SQL участника №1, согласованный с реализацией №3

Reference SQL получен offline из upgrade revision `202609250001` с naming convention
из backend/app/models.py (main 2978f17). Источник исполняемой схемы — Alembic.
Это копия текущего поведения для review, а не альтернативная миграция.

## Что создаётся

Схемы meta/core и шесть таблиц: data_sources, dataset_releases, countries, regions,
commodities, transport_modes. analytics/ml остаются логическими границами будущих
этапов: текущий revision их не создаёт. ID — BIGSERIAL, а не GENERATED ALWAYS.
created_at получает now(); retrieved_at не получает фиктивное время по умолчанию.
FK запрещают удаление используемых родителей (RESTRICT); UPDATE — NO ACTION.
Названия CHECK и UNIQUE совпадают с Alembic. Для commodities требуется lowercase code.

Вместо предложенных ранее partial indexes используется UNIQUE
(source_id, provenance_kind, upstream_version, synthetic_key). Дополнительного
индекса source_id нет; текущий UNIQUE начинается с source_id. Для regions индекс
UNIQUE(country_id,coding_scheme,code) обслуживает выборку регионов страны.
PK и UNIQUE создают свои индексы; отдельные дублирующие индексы не добавлены.

## Проверки

Только отдельная пустая одноразовая БД. Из корня репозитория:

```sh
psql "$TEST_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/tests/reference_foundation.sql
```

Для отдельной БД после alembic upgrade head:

```sh
psql "$TEST_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/tests/migrated_foundation.sql
```

Оба runner выполняют проверки в транзакции с ROLLBACK. Проверяются успешные вставки,
составной ключ регионов, FK, synthetic/external provenance и точные имена ограничений.
На ошибке psql возвращает ненулевой код. Sequence не транзакционны: только тестовая БД.
Существующие пользовательские данные и shared demo не использовать.

## Известные ограничения текущего revision

- External имеет synthetic_key=NULL: текущий UNIQUE не предотвращает повторы external.
  Это не исправлено этим reference SQL. До external ingest требуется решение №3.
- Seed road задаёт id=1 явно, но не продвигает sequence; первая автоматическая вставка
  mode может столкнуться с PK. Тестовые modes используют явные свободные ID.
- btrim проверяет обычные пробелы, но не запрещает строку только из табов/переводов строк.
- SQLAlchemy metadata не задаёт ondelete=RESTRICT, хотя revision задаёт; перед
  autogenerate №3 следует устранить этот drift.

Эти ограничения записаны явно, а не скрыты обещанием прохождения полного DB DoD.
