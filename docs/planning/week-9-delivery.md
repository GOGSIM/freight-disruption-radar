# Week 9 — участник №1

Ветка: `weak9`. Основа проверена по содержимому `main` после W8
(`7102b876c561534dabcf7aae686dbff35dde26e1`). Корневые настройки проекта,
README, Compose и схемы API не изменялись.

| Пункт README | Результат |
|---|---|
| US-specific schema assumptions | Аудит существующей migrated core и явно отделённых demo/FAF компонентов |
| Region coding schemes | Country + versioned scheme + string code; prepared lookup и DB-проверки изоляции |
| Nullable monetary value | Проверены NULL, известный 0, валюты/базы, ограничения metadata и фактический aggregation query |
| Commodity mapping architecture | Release-scoped crosswalk, many-to-one, quarantine неизвестных кодов; lookup и DB-тесты |
| Data Pack selector UI | Каталог API, scoped roads, проверка версии, карта/metadata, planned/empty/error/retry/stale/dispose |
| Замечание о SQL в корне | Четыре tracked W6-скрипта перенесены в database/examples/week-6; исправлен относительный include |

Подробности и границы: `database/docs/week-9-source-agnostic.md`.

Проверки:

- Node frontend: 79 тестов, production build.
- Python без внешних сервисов: 117 passed, 76 skipped, 44 subtests.
- PostgreSQL/PostGIS после W8: 3 новых теста проходят с откатом строк.
- DB-тесты W9 включены в `db-bootstrap` CI после применения миграций.
- Браузер: каталог существующего API, граф OSM (529 рёбер), переход к planned
  очищает метрики/дороги и блокирует повторную загрузку, возврат к ready работает.
- Перенос W6: содержимое сохранено; единственное изменение SQL — относительный
  путь `../../queries/affected_roads.sql`. Учебные DDL на БД не запускались.

Новые внешние data packs не объявлены готовыми; реальные Eurostat данные,
FreightProvider и C++ изменения принадлежат другим участникам. Переключение
каталога не подменяет контекст сохранённого MVP расчёта. Общий командный DoD
Week 9 не объявляется закрытым результатом только участника №1.

Локальные незакоммиченные SQL и пустой пользовательский `006_od_routes.sql`
сохранены отдельно от изменений W9 и не входят в коммит.
