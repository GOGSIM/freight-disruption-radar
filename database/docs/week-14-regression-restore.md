# week-14 — участник №1

Добавлены проверки фактической схемы Alembic, регрессии состояний карты и репетиция восстановления PostgreSQL/PostGIS. Основание — W14 README. Из W13 учтено замечание о несоответствии упрощённого benchmark рабочему пути: DB-тест вызывает установленную `analytics.affected_roads`, не переписанный spatial WHERE. Geography index candidate не устанавливается; ускорение функции не заявляется.

## DB-регрессии

`database/tests/week14/test_integrity.py` работает только при явно заданных `WEEK14_DATABASE_URL` и `WEEK14_DISPOSABLE_DB=1`. Каждому тесту создаётся отдельный source/release/graph с rollback; проверка не опирается на пустые таблицы и повторяется после restore. Identity sequences PostgreSQL не откатываются, поэтому нужна отдельная тестовая БД.

21 тест покрывает:

- неверные длины, NaN/Infinity, пустую геометрию, координаты вне WGS84, неверные SRID и geometry type;
- самопересекающийся hazard polygon, отсутствие hazard/from/to node и несовпадение версии графа;
- PK и scoped duplicate rules: одинаковое source record в snapshot запрещено, одинаковые edge ID в разных snapshot допустимы;
- дубликаты hazard geometries и freight records, сохранение неизвестной monetary value как NULL;
- настоящий `affected_roads` при двух перекрывающихся геометриях, intersects/dwithin и восьми повторениях в режимах auto/custom/generic — два ребра без дублей и с одинаковыми расстояниями;
- неизменяемость опубликованного графа, сценария и сохранённого результата.

Тесты проверяют SQLSTATE и имена ограничений, где они стабильны: случайная ошибка SQL не считается успешной проверкой FK/CHECK.

## Найденное исправление

Общий триггер `analytics.reject_scenario_mutation` обращался к `OLD.published` при DELETE из `scenario_results`, где такого столбца нет. Вместо ожидаемого запрета изменения получался `UndefinedColumn` (42703). Миграция `202611160001_week14_scenario_guard.py` сначала отсеивает таблицы/операции, которые не могут публиковать сценарий, затем проверяет переход unpublished → published. Запрет изменения сохраняется; корректная публикация сценария с override проходит. Историческая миграция не редактируется. Downgrade восстанавливает прежнюю реализацию; downgrade/upgrade проверены на восстановленной БД. Нужен review участника №3 для новой миграции.

## Карта

Новый `frontend/tests/week14-map-states.test.mjs` проверяет наблюдаемое состояние источников карты, а не наличие текста в исходнике:

- старые дороги/маршрут исчезают сразу при незавершённой загрузке;
- пустой набор дорог не вызывает расчёт маршрута;
- HTTP 503, повреждённый JSON и неверная геометрия очищают прежние данные; retry возвращает ready;
- dispose отменяет запрос и не допускает позднюю ошибку или повторную загрузку.

Используется настоящий API adapter с контролируемым transport и map double. Это controller/DOM-independent регрессии, не визуальная проверка WebGL. Существующие hazard/map/page tests также пройдены. Полная frontend-сборка и все 153 теста прошли.

## Backup/restore

`week14_db_checkpoint.py` предоставляет seed/capture/verify. Seed создаёт непустые synthetic roads/hazards/freight/impacts, OD assignment с упорядоченными рёбрами, populated materialized view, опубликованный scenario и сохранённый fixture-result. Этот result явно помечен `fixture: true`, он не выдаётся за вычисленный HTTP/native маршрут.

Capture фиксирует хеш всех строк таблиц и materialized views в meta/core/analytics/ml, Alembic revision, значения sequences (last_value/is_called), определения FK/CHECK/UNIQUE, индексов, пользовательских триггеров и функций. Verify повторяет сравнение и рабочий вызов affected_roads в read-only repeatable-read транзакции. Пустые критичные таблицы отвергаются. Не сравниваются owners/ACL, роли сервера и физические параметры хранения.

W17 добавляет явный `--profile application` для `capture/verify` настоящего приложения
без W7 SQL fixtures. Этот профиль запрещает `seed`, требует непустые scenario/results,
prediction batches/predictions и Alembic revision, использует format
`w17-application-db-v1` и не заявляет fixture-вызов `affected_roads`. Область hashes и
definitions сохраняется; app schema, owners/ACL/roles/server settings не проверяются.
Default `fixture` сохраняет исходный формат и oracle. Для application restore отдельно
используются HTTP/native `scripts.verify_week14_routing` и live W16 catalog/API checker.
Routing capture должен завершиться до DB capture/dump; до target verify запрещены
bootstrap/seed/migrations и новые расчёты. Fixtures и приложение используют разные БД.

Локально выполнено 16 ноября 2026:

1. Новый контейнер PostGIS 18 / 3.6, чистая `week14_source`, Alembic upgrade до `202611160001`.
2. 21 DB-тест прошёл; seed и capture выполнены.
3. `pg_dump -Fc`, затем создана новая `week14_target` через template0. До restore количество app schemas было **0**.
4. `pg_restore --exit-on-error --no-owner --no-privileges`. В target не запускались bootstrap, seed или миграции перед проверкой.
5. Checkpoint verify прошёл: данные, sequences и проверяемые определения совпали. После восстановления все **21 DB-тест** прошли.
6. На target выполнен downgrade новой миграции до `202611100001` и повторный upgrade; итоговый прогон 21 теста прошёл.

Обе БД изолированы друг от друга, но находятся на одном тестовом сервере Docker. Это доказательство восстановления БД в пустую БД, не полного восстановления сервера, API, модели или внешнего Houston dataset.

Evidence: `database/audits/week-14/source-checkpoint.json` и `verification.json`; дамп содержит только synthetic fixture, его SHA-256 записан, бинарный dump в Git не добавляется. После тестов sequences target продвинуты; equality проверяется **до** повторного запуска регрессий.

## Воспроизведение и передача №3

Полная последовательность задана отдельным `.github/workflows/week14-db.yml`: миграции, проверка downgrade/upgrade, DB-тесты, seed/capture, dump, template0 target, restore, verify и повтор DB-тестов. CI загружает checkpoint, SHA-256 дампа и JUnit обоих прогонов, но не сам дамп. Успех удалённого CI не заявляется до его выполнения.

Для ручного запуска на отдельной migrated БД:

```sh
export WEEK14_DISPOSABLE_DB=1
export WEEK14_DATABASE_URL='postgresql://USER:PASSWORD@HOST:PORT/DISPOSABLE_DB'
python -m pytest database/tests/week14 -q
python scripts/week14_db_checkpoint.py seed
python scripts/week14_db_checkpoint.py capture --checkpoint /tmp/week14-checkpoint.json
```

После dump/restore задать URL пустого восстановленного target и выполнить:

```sh
python scripts/week14_db_checkpoint.py verify --checkpoint /tmp/week14-checkpoint.json
python -m pytest database/tests/week14 -q
```

Участнику №3 передаются миграция, ограничения/триггеры и DB checkpoint для совместного review с его [PR #55](https://github.com/GOGSIM/freight-disruption-radar/pull/55). Его `verify_week14_restore.py` дополнительно проверяет API/ML artifact, сохранённые prediction/explanation и scenario result. Наш DB-checkpoint дополняет этот сценарий; полный совместный API/ML restore локально в этой ветке не выполнен. Не заявляем научную приёмку Houston или прохождение тестов, которые были пропущены.

## Исправление readiness после первого CI

Первый удалённый bootstrap CI обнаружил пропуск: `backend.app.db.EXPECTED_ALEMBIC_VERSION` оставался `202611100001`, хотя новая миграция уже установила `202611160001`. Таблицы были на месте, но readiness возвращал false; это блокировало DB readiness test и запуск healthy API в Compose. Ожидаемая версия синхронизирована с новой миграцией. Добавлены пять тестов: совпадение с единственным Alembic head, принятие актуальной версии и отказ при старой версии, отсутствующей таблице и отсутствии road mode.

Локально повторена подготовка db-bootstrap: чистая PostGIS-БД, все миграции, demo app schema и OSM snapshot (350 nodes / 529 edges). `test_db_foundation`, `test_db_roads`, `test_impacts_db` и новые readiness tests: **13 passed**, без пропусков. Полный Compose pipeline локально повторно не запускался; его результат проверяется новым удалённым CI.
