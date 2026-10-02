# Week 3 — результаты тестов, 2026-09-30

Ветка `week-3`. Результаты проверки SQL-дизайна и frontend перед review.

## SQL: PASS

Среда: PostgreSQL 18.6 (arm64), PostGIS 3.6.3 из официального
[Postgres.app](https://postgresapp.com/downloads.html). Отдельный временный кластер,
порт 55440. Рабочая БД и установленный PostgreSQL не изменялись.

Команда из корня репозитория:

```sh
psql "$TEST_DATABASE_URL" -X -v ON_ERROR_STOP=1 -f database/tests/reference_freight.sql
```

Код завершения 0. Проверены:

- W2: позитивные случаи и 23 уникальных негативных сценария.
- W3: позитивные случаи и 20 уникальных негативных сценариев.
- Ограничения FK/UNIQUE, отрицательные значения, NaN/Infinity, периоды,
  обязательные сведения о стоимости, пустая и невалидная геометрия.
- Реальный prepared query сводки: число групп и сумма тоннажа, сохранение NULL
  неизвестной стоимости и пустая выдача при несовпадающем commodity filter.
- ROLLBACK: схемы meta/core и созданное в транзакции расширение отсутствуют.
- В обеих наборах негативных сценариев нет повторяющихся SQL statements.

Сообщение PostGIS о self-intersection ожидаемо: оно относится к намеренно
невалидному полигону в негативном тесте. Сам тест прошёл.

## Frontend: PASS

Выполнены команды из package.json: test, typecheck, lint, build.
Из-за отсутствия npm в PATH скрипты запущены через доступный Node напрямую.
Все 8 тестов прошли (4 existing + 4 analytics), сборка успешна.
`typecheck` в текущем проекте означает node --check, а не проверку TypeScript.
Также прошёл git diff --check.

## Что этот прогон не подтверждает

- Alembic W3 ещё не создан: migrated runner и upgrade/downgrade/upgrade не проверены.
- Реальные FAF-данные, ETL idempotency и API integration пока не проверены.
- Нет утверждения о производительности на реальном объёме данных.

После тестов временный сервер остановлен, скачанный образ отключён.

## Повторная проверка 2026-10-01: synthetic release key

Формат fixture W2, поиск релиза W3 и domain-model приведены к
`etl.providers.faf.synthetic_release_key` из `origin/main` (4219d56):
`["dev-mini","1","synthetic",[["synthetic","local-v1"]]]`.
Список пар источников сохраняет порядок manifest; JSON без пробелов.

- PASS: результат функции из main совпадает с ключами обоих SQL-файлов и документации.
- PASS: reference_freight.sql на PostgreSQL 18.6 / PostGIS 3.6.3 — 23 сценария W2,
  20 сценариев W3 и позитивные проверки сводки.
- PASS: при намеренной подстановке старого плоского ключа новый guard останавливает
  тест до вставки зон с явной ошибкой; соединение откатывает транзакцию.

Это сверка контракта и reference SQL, не подтверждение реального FAF ingest в БД.

## Проверка после объединения с main, 2026-10-02

В week-3 включён main `cc37e8f`. Конфликт add/add в foundation_assertions.sql
разрешён с сохранением вложенного FAF-compatible synthetic key.

- PASS: 8 ETL unittest, включая стабильность ключа и повторный ingest.
- PASS: 8 frontend-тестов.
- PASS: reference_freight.sql — 23 негативных сценария W2, 20 сценариев W3,
  позитивные проверки и сводка; PostgreSQL 18.6 / PostGIS 3.6.3, ROLLBACK.
