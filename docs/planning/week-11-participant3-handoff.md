# W11 / участник №3 — Scenario API handoff

## Основа и ветка

- Ветка: `codex/week11-participant3-scenario-api`, отдельный worktree `build/worktrees/week11-participant3`.
- Основа: `origin/main` = `8315cb2ddbad1c83bdfcdba762370a96d9ccbd8f` (на 2026-11-09, проверено через GitHub API; W10 PR #30, #31, #35, #38 вошли в main).
- Незакоммиченный README исходного checkout не переносился.

## Контракт и реализация

- `POST /api/v1/scenarios/resolve-edges`: проверяет snapshot, принимает edge IDs и/или GeoJSON Polygon, возвращает ID, `graph_version`, `network_release_id`.
- `POST /api/v1/scenarios`: сохраняет неизменяемый сценарий и overrides в одной транзакции. `GET /api/v1/scenarios/{id}` читает его.
- `POST /api/v1/routes/compare` с `scenario_id` вызывает request-specific native overlay; ответ W10 сохранён. `X-Scenario-Result-ID` указывает сохранённый результат, доступный через `GET /api/v1/scenarios/{id}/results/{result_id}`.
- Блокировки поддержаны для dev-mini, Houston и EU. Risk override только для dev-mini с проверенным `risk_context`; EU shortest-only. Недостижимый путь: HTTP 404 с `X-Scenario-Result-ID`, сохранённый статус `unreachable`.
- Запись закрыта по умолчанию. Compose задаёт `APP_ENV=development`, `SCENARIO_WRITE_ENABLED=1`, разрешённые локальные Origins; API и frontend слушают только `127.0.0.1`.
- Миграция `202611090001_week11_scenarios.py` создаёт три таблицы analytics, уникальность override на ребро, immutable triggers. Принадлежность edge проверяет загруженный snapshot, включая файловый EU граф.
- Договорённость для интеграции: таблицы и Python API описаны в `contracts/scenario-v1.md`; native метод `RouterGraph.scenario_path(...)` добавлен без изменения старых вызовов.

## Проверки

- Чистая PostGIS: `alembic upgrade heads`, `downgrade -1`, повторный `upgrade heads` — успешно.
- C++: `ctest --test-dir build/cpp-router-tests -C Release --output-on-failure` — 48/48.
- Контейнер: `docker compose -p w11-p3 exec -T api python -m pytest backend/tests/test_scenarios_db.py backend/tests/test_scenarios_e2e.py backend/tests/test_scenarios_native.py backend/tests/test_openapi_snapshot.py -q` — 11/11.
- ETL — 71 passed, 4 skipped; ML — 39 passed, 4 subtests; frontend `npm test` — 101/101; typecheck и build — успешно.
- Локальный Compose на портах 5435/8001/8081: `scripts/verify_compose_mvp.py` успешно. Страница Scenario Simulator загрузилась в браузере; исправлен MIME тип MapLibre `.mjs`.
- Ручные HTTP проверки: Houston baseline → block → alternate → baseline; EU baseline → block → unreachable → baseline; EU risk → 503.
- Полный `pytest backend/tests -q` в Compose запущен, но остановлен после длительного ожидания без прогресса; итог полного набора не заявляется. Сквозной UI клик → сохранение → сравнение ещё требуется проверить совместно при интеграции.

## Интеграция

Нужны совместное ревью контракта таблиц с участником №1, native boundary с участником №2 и общий Compose demo после их интеграции в main. До этого общий DoD W11 остаётся открытым. Локальный стек проверки: `docker compose -p w11-p3` и порты `POSTGRES_PORT=5435`, `API_PORT=8001`, `FRONTEND_PORT=8081`.
