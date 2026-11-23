# W17 · Участник №3 · Реализация Дня 2

Дата: **23 ноября 2026**, Europe/Moscow. Плановый бюджет 420 минут:
120 search + 120 resolver/boundaries + 60 capabilities + 60 resilience + 60 verification/handoff.
Это бюджет, а не заявление о семи фактически затраченных часах.

**Результат: backend implementation candidate опубликован и проверен. Совместная
приёмка Д2 остаётся открытой:** реальные адресные пары, принятие thresholds и API
decisions №1/№2, public Photon/live address flow и UI/map проверка не подтверждены.
Никакие fixture thresholds не объявлены принятыми production значениями.

## Цепочка и scope

| Поле | Значение |
|---|---|
| Родитель | `codex/week17-participant3-day2-plan`, опубликованная интеграционная вершина |
| Полный исходный SHA | `e889b7d8eb30aa7024c547aa74947cba525cb702` |
| Реализационная ветка | `codex/week17-participant3-day2-geocoding-resolve` |
| Runtime/contracts/tests commit | **`5c323d411d21d5822ccae8b15a9b402a1bc8274b`** |
| Изоляция | `build/worktrees/w17-day2`; отдельный locked `build/w17-day2-venv`, без личного `.env` |
| Публикация | Runtime commit отправлен в дневную ветку; remote tracking настроен на origin |
| Общий PR | [#68](https://github.com/GOGSIM/freight-disruption-radar/pull/68), постоянный head `codex/week17-participant3`, base main, Draft |

Новая ветка создана после fetch из актуальной интеграционной вершины, включающей
план Д2 и весь Д1. Ancestry проверена. Runtime commit содержит 29 файлов; последующий
commit этого отчёта меняет только docs. После публикации report постоянная ветка
продвигается fast-forward, без force/reset/cherry-pick, новых PR и merge в main.

## Реализовано

| Область | Поведение / доказательство |
|---|---|
| Search | Async `GET /api/v1/geocoding/search`: required pack/q, NFKC/trim, 3–200 chars, language allowlist, ≤5 candidates, bbox pre/postfilter, explicit provenance; demo catalog local |
| Lifespan | Один async service/transport на worker, closure в shutdown, injected factories/settings для tests; no public calls при import/create_app/capabilities; default provider off |
| Resolve | `POST /api/v1/route-endpoints/resolve`: pack/graph/network/snap-policy identity, strict coordinates, inclusive bbox, deterministic nearest, Haversine distance, обе стороны в result/error |
| Общая защита | Baseline, scenario и diagnostics используют одну pure функцию до prediction/native/save. Прямой POST без предварительного resolve не обходит policy |
| Совместимость | ID-only/mixed, zero/null geometry, unreachable, immutable saved GET, scenario result headers и current Scenario/Diagnostic integer release fields сохранены |
| EU | Neutral origin, полный arrival set с neutral, signed-int64 precision; sample не выдаётся за construction policy полного v2 |
| Capabilities | Independent per-pack native/analytics/ML/scenario/geocoder states, nullable policy; bounded read-only DB metadata probe, no dummy writes/inference/import/public search |
| Resilience | Д1 cache/limiter подключены как единый app service; HTTP concurrency/single-flight, failures/cooldown, 429/Retry-After/X-Request-ID, access-log privacy; cached hits не продлевают live evidence |
| Contracts | Pydantic models и OpenAPI добавляют три paths и optional identity headers; все прежние component schemas сохранены. Все 19 draft fixtures проверены против реализованных models |
| Config/docs | Opt-in GEOCODING_* и ROUTING_ENDPOINT_POLICIES_JSON в example/Compose; [руководство](../api/geocoding.md), README и API guide предупреждают о policy и старых coordinate forms |

Код: [общая policy](../../backend/app/endpoint_policy.py),
[HTTP handlers](../../backend/app/geocoding_api.py), [models](../../backend/app/geocoding_schemas.py),
[capabilities](../../backend/app/capabilities.py), [main/lifespan](../../backend/app/main.py).
Полная [последовательность и матрица Д2](week-17-participant-3-day-2-plan.md) остаётся
историей плана на исходном SHA, а не текущим описанием отсутствующего runtime.

### Важное изменение доступности coordinates

По умолчанию **нет ни одной принятой snap policy**, в том числе demo. Coordinate
requests дают 503 `endpoint_policy_unavailable`; ID-only routes продолжают работать.
Это затрагивает текущие старые frontend формы с coordinates. README явно сообщает
об этом; [руководство](../api/geocoding.md) показывает отдельную synthetic test config.
Не активировать Houston 500 m/EU 1000 m без проверки адресов/coverage и решения владельцев.
`CONNECTOR_MAX_DISTANCE_M=25000` не используется для адресного resolver.

Optional `If-Routing-Graph-Version`, `If-Routing-Network-Release` и
`If-Endpoint-Policy-Version` реализованы как additive reviewable candidate.
Наличие реализации и updated OpenAPI **не означает согласование** этих предложений
командой. Stale supplied identity даёт 409, malformed —422, без compute/save.

Capability `unknown` используется честно: один DB metadata probe не доказывает
полный EU analytics import, наличие подходящего hazard/impact context, согласованные
PostGIS geometries или успешность сценарных triggers/transactions. INSERT probes
и inference ради готовности не выполняются. Несовместимые ML-контексты не включены.

## Проверки на runtime SHA

CPython **3.11.7**, frozen/all-extras из неизменённого uv.lock: FastAPI 0.141.1,
Starlette 1.6.0, AnyIO 4.15.1, httpx2 2.13.1, Pydantic 2.13.5, pytest 9.1.1.
Новый venv установлен `uv sync --offline --frozen --all-extras` из проверенного
локального uv cache; старый venv или model artifacts не копировались.

| Группа | Результат / граница |
|---|---|
| API/contract/guards на committed `5c323d4` | **230 passed, 40 subtests passed**, 11.69 s; fake/no-native API environment, provider/storage fixtures |
| Native/HTTP на committed `5c323d4` | **64 passed, 0 skipped**, 26.78 s; настоящий вновь собранный binary, full EU v2, Houston control, native scenarios/diagnostics |
| CTest | **61/61 passed**, 2.07 s, включая pybind import; C++ sources не изменены |
| Связанные ETL/ML/inference/migration unit | **79 passed, 4 subtests passed**, 1.46 s; repositories mocked, это не live PostgreSQL |
| OpenAPI | Нет удалённых старых paths, все прежние component schemas равны исходным; 3 добавленных paths. Snapshot test прошёл |
| Draft fixtures | 19 source JSON разобраны и validated against current models, не только текстовые assertions |
| Lint/docs/config | Targeted Ruff новых modules/tests и затронутых main/router/schema files прошёл; Compose YAML parses; guide JSON/local links проверены; diff checks пройдены |
| DB freeze files-only | OK, revision `202611160001`, 15 files, **database_checked=false** |
| Backend W16 inventory | **Expected FAIL**: backend/ML component differs from candidate inventory |
| Router W16 inventory | **Expected FAIL**: routing component differs from candidate inventory |
| CI runtime commit | PR-triggered workflow runs пусты; отсутствие runs не green CI |
| Manual public Photon / реальные address pairs / UI | **Не выполнено / pending**, не заменено fixture success |

Native module:

```text
build/native/Release/freight_router_py.cp311-win_amd64.pyd
SHA-256 d5ebbae1fce510d0065a193719ef54371120280c926e8c94dffc60d468e91b8f
MSVC 19.50.35724.0, Visual Studio 18 2026, CMake 4.4.3
```

Сборка использовала текущее C++ дерево и локальные Catch2 sources, binary/build
остаются ignored. Первый MSBuild внутри sandbox завис; после проверки собственного
process tree остановлена только эта сборка. Повтор вне sandbox с одним worker и
`/nodeReuse:false` завершился. Первые native skips из-за очищенного PYTHONPATH
не приняты за результат: runner получил explicit W17_NATIVE_MODULE_DIR, затем
вся группа действительно выполнилась без skips.

Ключевые native flows: demo catalog A/Б → resolve → C++ route; scenario detour и
unreachable с result header, diagnostic branches, saved GET после выключения policy
без новой записи; Houston **fixture** geocoder с coordinates контрольных OSM nodes →
resolve → точные pinned edge IDs и distance 1082.754 m; full EU controls и same-point
neutral targets. Сеть Photon и модель реального Houston этим не проверены.

Legacy coordinate tests получили явные `test-*` policies вместо небезопасного
default. Никакие tests не удалены ради pass. Strict numeric validation, same-key
HTTP concurrency, TTL/context isolation, logging redaction включая redirect slash,
partial readiness и все три no-predict/no-native/no-save guards покрыты.

В tests остаются deprecation warnings AnyIO BlockingPortal и старого Starlette
HTTP_422 constant. Они не скрывают skips/failures и не являются причиной обновления lock.

### Повторение

Из чистого checkout без личного .env и DB env; отключить сторонние pytest plugins,
использовать frozen venv и внешний process timeout. Полный bounded runner и команды
приведены в [§12 плана](week-17-participant-3-day-2-plan.md#12-точные-команды-будущего-выполнения-и-требования-к-среде).
Фактический local runner — `build/check.py`; новые logs — `data/processed/w17-day2/`,
первые exploratory logs сохранились в `data/processed/w17-day1/` этого же worktree.

```powershell
uv run --frozen --no-sync python build/check.py api 180 backend/tests/test_route_endpoints.py backend/tests/test_geocoding_api.py backend/tests/test_data_pack_capabilities.py backend/tests/test_geocoding.py backend/tests/test_w17_draft_contracts.py backend/tests/test_routing_adapter.py backend/tests/test_contract_schemas.py backend/tests/test_openapi_snapshot.py backend/tests/test_mvp.py backend/tests/test_api_errors.py backend/tests/test_app.py backend/tests/test_scenarios_validation.py backend/tests/test_week10_eu_risk_guard.py backend/tests/test_week12_houston_guard.py backend/tests/test_scenario_routing_guard.py -q -rs
$env:W17_NATIVE_MODULE_DIR = (Resolve-Path build/native/Release).Path
uv run --frozen --no-sync python build/check.py native 300 backend/tests/test_w17_native_flow.py backend/tests/test_native_routing_e2e.py backend/tests/test_scenarios_native.py backend/tests/test_scenario_overlay_boundary.py etl/tests/test_eu_turn_endpoints.py backend/tests/test_week10_eu_routing.py backend/tests/test_week12_risk_diagnostics.py -q -rs
ctest --test-dir build/native -C Release --output-on-failure
```

Для команды native runner сохраняет только explicit W17_NATIVE_MODULE_DIR, а не
произвольный inherited PYTHONPATH. В этой Windows среде asyncio/socketpair и MSBuild
потребовали разрешённого запуска вне sandbox; tests не обращались к личной БД.
Synthetic fixed prediction tests не являются научной валидацией реального ML.

## Freeze и незавершённая приёмка

Оба W16 inventory JSON сохранены. В Д2 изменились schemas/routing/diagnostics/OpenAPI/
Compose и добавились app modules, поэтому component mismatch ожидаем; проверки
не отключены и hashes не перезаписаны ради green. C++ sources, DB migrations,
личные .env/DB/volumes, uv.lock и pyproject.toml не изменены. Live DB/Compose/restore,
frontend E2E, new model training и release/tag не выполнялись.

- [x] Search/resolve/capabilities и lifecycle реализованы как reviewable candidate.
- [x] Общая validation всех трёх route входов, strict coordinates и identity checks.
- [x] Real native build/CTest/controls и guarded scenarios/diagnostics проверены.
- [x] Errors/cache/limiter/privacy, DTO/fixtures/OpenAPI и текущие guards проверены.
- [x] Config docs и готовые тексты handoff подготовлены; самостоятельно не отправлены.
- [ ] №1 подтвердил coverage, реальные пары, labels и thresholds.
- [ ] №2 подтвердил candidate contract/headers/numeric boundary и получение handoff.
- [ ] Ограниченный manual public Photon → accepted policy → C++ route пройден.
- [ ] Совместный UI/map flow и stale-candidate behavior подтверждены №1/№2.
- [ ] Live DB/CI/new inventory acceptance закрыты на итоговом недельном SHA.

## Передача №1/№2 — подготовлена, не отправлена

> №1: нужны по две проверенные открытые пары Houston/EU, coordinates/provenance,
> boundary/inside-bbox-far cases и measurements для выбора thresholds; demo policy
> и labels отдельно. Ни Houston 500 m, ни EU 1000 m не активированы по умолчанию.

> №2: три URL теперь реализованы, schema — OpenAPI, детали — docs/api/geocoding.md.
> Выбор candidate явный; API {lat,lon}, GeoJSON [lon,lat], IDs strings. EU сохраняет
> весь target set, в текущий compare отправляй исходные coordinates. Optional
> If-Routing-* headers проверяются одинаково baseline/scenario/diagnostics. Coordinate
> flow без explicit policy даст 503, в том числе из старых forms; нужны ваши решения
> и UI обработка. 429/Retry-After и request/result headers доступны. До совместного
> review implementation candidate не означает согласованный контракт.

Следующий основной этап — Д3 same-origin proxy/config и frontend consumer boundary,
без потери headers/Origin semantics. Параллельно закрыть внешние условия приёмки Д2;
их нельзя объявить закрытыми только из-за готового proxy. Полные disposable DB/model/
startup/restore и inventory reconciliation — Д4/Д5 либо явный выделенный резерв.
