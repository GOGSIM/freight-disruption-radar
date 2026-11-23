# W17 · Участник №3 · Результат Дня 1

Дата: **23.11.2026**, Europe/Moscow. Плановый бюджет **360 минут**:
baseline 60 + contracts 120 + adapter 120 + config/handoff 60.
Это бюджет, а не заявление о шести часах фактически затраченного времени.
Начало выполнения — около 18:28; runtime commit опубликован в 18:43.

**Результат реализации Д1 готов к рассмотрению; командная приёмка остаётся открытой.**
Реализована и проверена offline основа геокодера, опубликованы проекты трёх API
contracts и config/handoff. Новые live endpoints относятся к Д2, proxy — к Д3.
Coverage/реальные адресные пары/thresholds и решения №2 ещё не получены.

## Git и проверяемая исходная точка

| Поле | Значение |
|---|---|
| Исходная интеграционная ветка | `codex/week17-participant3` |
| Проверенный parent SHA | `1dca6bf6e427190c6ff133de42e89d5d5cb3f993` |
| Актуальный main при старте | `63d666eea08aade32011625c3a0af88de64f2a2e` |
| Дневная ветка | `codex/week17-participant3-day1-foundation` |
| Runtime/contracts/tests commit, повторно проверенный после commit | **`c0043d8c1962c31a22907d64020074a5c946c10c`** |
| Родительская ветка | `codex/week17-participant3`; исходные commits плана и последующие исправления сохранены |
| Изоляция | Новый worktree `build/worktrees/w17-day1`, без личного `.env`; отдельный `build/w17-day1-venv` |
| Общий PR | [#68](https://github.com/GOGSIM/freight-disruption-radar/pull/68), постоянный head `codex/week17-participant3`, base `main`, остаётся Draft |

Fetch main/integration выполнен через HTTPS без изменения origin URL. Начальное
дерево было чистым. Runtime commit уже отправлен в дневную ветку. Документирующий
commit с этим отчётом добавляет только docs; runtime evidence относится к точному
SHA выше. Дневная вершина вместе с docs продвигается в постоянную ветку только
fast-forward, обычным push, без force/reset и merge в main.

Применимых AGENTS.md не найдено. CONTRIBUTING и правило пользователя о лестнице
веток соблюдены. Отдельный W17 Issue не найден; его текст подготовлен для
командного процесса, самостоятельно Issue/сообщения не опубликованы.

## Что реализовано

| Блок | Результат |
|---|---|
| Baseline, бюджет 60 мин | Locked environment; воспроизведён и локализован HTTP timeout; изолированный повтор и HTTP группа прошли; unit/ETL/ML/native availability и CI проверены отдельно |
| Contracts, бюджет 120 мин | [Draft index](../../contracts/drafts/README.md), три спецификации, 19 JSON fixtures; независимые capabilities, ошибки поиска/resolve, graph identity, EU target sets; не действующий OpenAPI |
| Adapter, бюджет 120 мин | [Geocoding service/DTO](../../backend/app/geocoding.py), [Photon provider](../../backend/app/geocoding_providers/photon.py), server settings; total deadline, bounded body/cache/in-flight, single-flight, local limiter/cooldown, нормализация и synthetic demo catalog |
| Config/handoff, бюджет 60 мин | [Интерфейс, ownership, decision log и готовые тексты](../../contracts/drafts/w17-config-handoff.md); `/api/v1` same-origin + explicit absolute dev override; список nginx/Compose/build/consumer правок Д3 |

Пакет contracts подготовлен до завершения проверок adapter. Это делает его
доступным №2 без ожидания live backend; фактическая передача/ответ не подтверждены.

Provider/service асинхронные, один event loop и worker, transport и часы injectable.
`httpx2==2.13.1` из lock предоставляет AsyncClient/MockTransport; новая зависимость
не добавлялась. Lifecycle wiring в FastAPI не выполнен: Д2 должен создать один
service и закрывать его при shutdown. Никакого HTTP при import/create_app.

Photon выключен по умолчанию. HTTPS origin либо loopback HTTP, fixed `/api`,
redirects/retries off, total deadline 5 s, connect ≤1 s, 256 KiB/50 features,
выдача service ≤5. Cache 256 записей: positive TTL 300 s, empty TTL 30 s;
1 attempt/s, burst=1; Retry-After seconds/date 1…60 s. Эти defaults — настройки
приложения, не официальная provider quota. Ограничения процесса и все настройки
описаны в handoff, включая необходимость общей квоты при нескольких workers.

Даты условий перепроверены 23.11.2026 по [официальному Photon README](https://github.com/komoot/photon#demo-server)
и [API docs](https://github.com/komoot/photon/blob/master/docs/api-v1.md): demo
допускает умеренную нагрузку, может ограничиваться, availability не гарантирована.
Live address lookup не выполнялся; автоматического public Nominatim fallback нет.

## Проверки и границы доказательств

ОС Windows, CPython **3.11.7**. `uv sync --frozen --all-extras` установил отдельное
окружение без изменения `uv.lock`: FastAPI 0.141.1, Starlette 1.6.0, AnyIO 4.15.1,
httpx2 2.13.1, Pydantic 2.13.5, pytest 9.1.1. Загрузка зависимостей потребовала
разрешённого запуска вне sandbox; установка после загрузки завершилась успешно.

| Проверка | Фактический результат |
|---|---|
| Исходный Backend freeze на parent SHA | OK, 164 files, `d0d99d317af6eae4199c4a3b8e972a32320ef1f9ac1172410f174ba79011d6e0`, pending=0 |
| Исходный и повторный Router freeze | OK, 86 files, `a7e288e4e630860c3de19b4c21e8719db9f14ddef97a00c43e2372281178823c`, pending=1; pending не удалялся |
| DB files-only | OK, 15 files, revision `202611160001`, **database_checked=false** |
| MVP HTTP test внутри sandbox | TIMEOUT, процесс остановлен через 90 s, stack dump каждые 30 s |
| Минимальное приложение FastAPI/TestClient внутри sandbox | TIMEOUT через 60 s, тот же stack ещё на client-enter |
| Тот же MVP HTTP test вне sandbox, тот же locked environment | **1 passed**, 0.80 s, исходный test/runtime не изменялся |
| HTTP группа MVP/errors/app/scenarios | **31 passed**, 2.81 s; AnyIO BlockingPortal deprecation warning |
| Исходный короткий unit/contract/guard/manifest/feature набор | **40 passed, 40 subtests passed**, 2.05 s |
| Итоговый набор geocoding + drafts + исходный короткий набор | **137 passed, 40 subtests passed**, 1.98 s, повторён на committed runtime SHA выше |
| Связанные EU ETL/road graph/ML inference/native availability | **51 passed, 5 skipped, 4 subtests passed**, 1.45 s |
| Настоящий native module | `find_spec('freight_router_py') is None`; 2 EU native и 3 native vertical-slice tests skipped; сборка не выполнялась |
| Backend W16 inventory после Д1 | Ожидаемый FAIL: `backend/ML component differs from candidate inventory`; snapshot не пересчитывался |
| JSON/link/scope/diff checks | JSON проверены draft tests; локальные ссылки проверяются перед docs commit; `git diff --check` обязателен перед обоими commits |

Диагноз HTTP: thread AnyIO portal ожидал в
`socket.accept → socket.socketpair → asyncio.proactor_events._make_self_pipe`,
основной thread — в `TestClient.__enter__`. Минимальный FastAPI reproducer без
registry/DB завис там же. Вне sandbox regression завершилась. Это доказательство
ограничения данного запуска, а не повод удалить тест, менять зависимости либо
приравнять mocked HTTP к live DB/native API acceptance.

Итоговые 137 = 74 geocoding + 23 draft-data + 40 исходных tests. Geocoding tests
проверяют normalization, int64 precision, malformed/all-invalid/empty, query/config
validation, bbox postfilter, LRU/TTL/negative cache, context/language/limit separation,
single-flight/caller cancellation/shutdown, capacity, own/provider throttling,
Retry-After, deadlines/stream close, redirects/body limit, provenance/privacy.
В suite AsyncHTTPTransport запрещён, Photon использует MockTransport, DB не нужна.

Fake routing adapter checks не являются проверкой compiled C++. Live DB, native
controls, Docker startup/restore и ML reproduction не запускались. Frontend не
изменён, frontend build/E2E не заявлены пройденными. Сеть Photon не проверена.

### Команды повторения

Из чистого checkout без личного `.env`, в отдельной сессии с удалёнными
DATABASE_/ALEMBIC_/POSTGRES_/PG*/RISK_/MODEL_/ROUTING_/SCENARIO_ settings:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path (Get-Location) 'build/w17-day1-venv'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
uv sync --frozen --all-extras
uv run --frozen --no-sync python -m pytest backend/tests/test_geocoding.py backend/tests/test_w17_draft_contracts.py -q -rs
uv run --frozen --no-sync python -m pytest backend/tests/test_contract_schemas.py backend/tests/test_openapi_snapshot.py backend/tests/test_routing_adapter.py backend/tests/test_week10_eu_risk_guard.py backend/tests/test_week12_houston_guard.py backend/tests/test_scenario_routing_guard.py backend/tests/test_migration_readiness.py etl/tests/test_manifest.py ml/tests/test_features.py -q -rs
uv run --frozen --no-sync python -m pytest backend/tests/test_mvp.py backend/tests/test_api_errors.py backend/tests/test_app.py backend/tests/test_scenarios_validation.py -q -rs
uv run --frozen --no-sync python -m pytest etl/tests/test_eu_turn_endpoints.py etl/tests/test_eu_ambiguous_turns.py etl/tests/test_eu_road_graph.py etl/tests/test_road_graph_provider.py ml/tests/test_inference.py backend/tests/test_native_routing_e2e.py -q -rs
uv run --frozen --no-sync python -m scripts.verify_router_freeze --check docs/routing/router-freeze.json
uv run --frozen --no-sync python -m scripts.verify_week16_db --files-only
```

Использовать внешний subprocess timeout: 90 s для одиночного HTTP, 120 s HTTP
группы, 180 s unit группы; `faulthandler.dump_traceback_later(30, repeat=True)`
не заменяет остановку процесса. Harness и stdout/JUnit оставлены в игнорируемых
`build/check.py` и `data/processed/w17-day1/` рабочего worktree. В sandbox этой
Windows среды async checks требуют того же разрешённого запуска вне sandbox.

### CI

На parent `1dca6bf`: check-runs `total_count=0`, combined statuses пусты, PR-triggered
workflow runs пусты. Это **нет результатов**, не green CI. GitHub connector
отклонил `/actions/workflows` по allowlist (`INVALID_ARGUMENT`), состояние
enabled/disabled через него не установлено. После продвижения head PR нужно
проверить результаты для новой вершины; обновления runtime не являются CI approval.

## Freeze, зависимости и следующий день

Backend scope включает новые adapter файлы, settings и весь contracts/drafts.
Д1 сознательно начинает W17 development cycle. Перед commit checker также
отказывался от uncommitted scoped files; после runtime commit сообщает именно
inventory mismatch. Это ожидаемый открытый gate. W16 evidence, router pending,
OpenAPI, migrations и личные `.env`/DB/volumes не изменены; gates не отключались.

- [x] Цепочка сохранена; runtime commit опубликован в дневную ветку.
- [x] Locked baseline и HTTP диагностика выполнены; результаты разделены по виду.
- [x] Три draft contracts и JSON fixtures доступны для UI без live backend.
- [x] Основа adapter/config/cache/limiter и dev-mini проверены offline.
- [x] Config/proxy interfaces и тексты передачи подготовлены, самостоятельно не отправлены.
- [ ] №1 подтвердил coverage, labels, реальные пары Houston/EU и snap thresholds.
- [ ] №2 подтвердил спорные поля/errors/identity/API base и получение пакета.
- [ ] Native/DB/live geocoding/CI acceptance и новый согласованный freeze baseline.

На Д2: получить pending решения из handoff; controller/DTO mapping и lifecycle;
search/resolve/capabilities handlers; общая snap policy для ordinary/scenario;
ошибки 429/503 и OpenAPI после contract review; реальный address → C++ route.
Houston 500 m/EU 1000 m пока не активировать. Native/DB интеграцию планировать
явно в Д2/Д4, без скрытого расширения бюджета. Proxy/consumers — Д3.

Следующую дневную ветку создавать от завершённой вершины Д1 либо идентичной
обновлённой интеграционной ветки, включая этот docs commit. Отдельный PR не нужен.
