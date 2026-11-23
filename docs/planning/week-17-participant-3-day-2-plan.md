# W17 · Участник №3 · План Дня 2: адресный поиск и проверка координат

Дата исследования: **23 ноября 2026**, Europe/Moscow. Владелец: №3 — Python Backend, ML, геокодирование и интеграция запуска.

**Статус: план будущего выполнения, не реализация Д2.** В этом этапе добавляется только данный документ. Три новых endpoints отсутствуют в действующем API. Примеры имеют статус draft; согласование №1/№2 не подтверждено. Пользователь отдельно подтвердил отсутствие новых решений вне репозитория. Все интервалы ниже относятся к будущим **420 минутам**, а не к затраченному времени подготовки документа.

**Последующее выполнение Д2:** backend candidate реализован на `5c323d411d21d5822ccae8b15a9b402a1bc8274b`; текущие endpoints, проверки и открытые условия приёмки — в [отчёте Д2](week-17-participant3-day2-report.md). Утверждения ниже об отсутствии runtime относятся к исходному SHA подготовки плана, не к состоянию после реализации.

## 1. Цель, результаты и условия приёмки

За семь часов подключить существующую основу геокодера к API, реализовать общий resolver и независимо наблюдаемые capabilities, сохранив C++ расчёт и текущие route/scenario contracts.

Измеримые backend результаты Д2:

1. `GET /api/v1/geocoding/search` возвращает до пяти нормализованных кандидатов либо честные empty/validation/provider errors. Учебный `dev-mini` не обращается к Photon.
2. `POST /api/v1/route-endpoints/resolve` проверяет A/Б, identity и принятую per-pack policy, возвращает distance/snapped identity либо причину отказа каждой стороны. Успешная привязка не считается найденным путём.
3. Единая проверка защищает **baseline, scenario и diagnostics**, включая прямой POST без предварительного resolve. Невалидная точка не вызывает inference/native calculation и не сохраняет фиктивный result.
4. `GET /api/v1/data-packs/{id}/capabilities` независимо описывает routing, analytics, ML, сценарные операции и geocoding. Отсутствие БД не скрывает доступный file-based shortest.
5. Unit/API/contract checks проходят в чистой locked environment; настоящий native и manual live search имеют отдельные результаты. OpenAPI обновляется только во время будущей реализации согласованных contracts.
6. №2 получает точные URL, JSON, headers, координатные соглашения и ограничения. Подготовленные материалы не называются полученными или согласованными без подтверждения.

**Совместная приёмка Д2:** ввод двух проверенных адресов Houston → явный выбор candidates → resolve → фактический маршрут существующим C++ router → линия на общей карте; повтор координатами/смешанным вводом; отказ вне покрытия и далеко от сети. EU проверяется на полном v2 runtime и сохраняет все arrival states. №3 может воспроизвести цепочку через HTTP без UI; состояние формы, маркеров и карты подтверждают №2/№1.

При отсутствии принятых thresholds/адресных пар или native среды backend реализацию и fixtures можно подготовить, но соответствующая live/совместная приёмка остаётся **blocked/pending**, а не pass.

## 2. Git: исходный SHA и цепочка

| Поле | Проверенный факт |
|---|---|
| Начальная ветка | `codex/week17-participant3`, чистое дерево |
| Родительская опубликованная дневная ветка | **`codex/week17-participant3-day1-foundation`** |
| Постоянная интеграционная ветка, тот же parent HEAD | **`codex/week17-participant3`** |
| Полный исходный SHA обеих веток | **`78d48b1d364d260ceaeb5f55474e0a6ad27be457`** |
| Runtime/contracts/tests Д1 | `c0043d8c1962c31a22907d64020074a5c946c10c`; следующий `78d48b1` добавил только docs |
| Ветка плана Д1 | `codex/week17-participant3-day1-plan` → `6e143598747fd8e98f8c3cbcdcc0f164fe8d86d0` |
| `origin/main` при новом fetch | `63d666eea08aade32011625c3a0af88de64f2a2e` |
| Созданная ветка этого этапа | **`codex/week17-participant3-day2-plan`** |
| Основание создания | Актуальная `origin/codex/week17-participant3`, идентична завершённой дневной вершине Д1 |
| Изолированное место | `build/worktrees/w17-day2-plan`, новый worktree, личный `.env` не копировался |
| Имя local/remote до создания | Свободно: local branch отсутствовала, `git ls-remote --heads ... refs/heads/codex/week17-participant3-day2-plan` вернул пусто |
| Ancestry | `git merge-base --is-ancestor origin/codex/week17-participant3-day1-foundation codex/week17-participant3-day2-plan` → **0** |
| Обновление refs | HTTPS fetch конкретных main/integration/day1 refs, origin URL не менялся, без force/reset/cherry-pick |

```text
main@63d666e
  └─ day1-plan@6e14359
      └─ integration workflow@1dca6bf
          └─ day1 runtime@c0043d8
              └─ day1 report@78d48b1
                  └─ codex/week17-participant3-day2-plan [этот документ]
                      └─ будущая ветка реализации Д2 [создать после публикации плана]
```

[Общий PR #68](https://github.com/GOGSIM/freight-disruption-radar/pull/68): `open`, **Draft**, head `codex/week17-participant3`, base `main`. На момент чтения head равен исходному `78d48b1`. Действующее пользовательское правило уже разрешает fast-forward постоянной ветки к завершённым этапам: после commit/push документа продвинуть её обычным `merge --ff-only` и push. Нового PR, изменения статуса Draft, запроса review или merge в main не делать. Следующая реализационная ветка начинается **после этого plan commit**, включая все исправления.

Если remote продвинется до публикации, повторить fetch/ancestry. При расхождении сохранить локальную работу и исследовать commits; не сбрасывать ветки. При занятом имени следующего этапа проверить историю и выбрать свободный суффикс. Squash относится только к финальному общему PR, не к ступеням цепочки.

Применимых AGENTS.md в ранее проверенных родительских каталогах и текущем repo не найдено. Пользовательская цепочка переопределяет историческое «работать в main» недельного плана и обычное «каждая ветка от main» CONTRIBUTING.

## 3. Реестр источников и актуальность

Доказательства поведения: code/manifest на указанном SHA → результат команды с окружением → действующий OpenAPI → текущие guides → draft и исторические reports. Наличие Markdown не доказывает наличие endpoint.

| Источник | Определяет | Актуальность / противоречие |
|---|---|---|
| [Недельный план W17](week-17-unified-product-plan.md), прочитан полностью | Порядок, 7 ч Д2, A04–A14, ownership, границы недели | Основной scope; R02 «geocoder не найден» описывает предшествующий SHA, основа уже добавлена; работа в main переопределена |
| [План Д1](week-17-participant-3-day-1-plan.md), прочитан полностью | Проекты полей, examples, политика, timeboxes, guard invariants | История подготовки плюс ссылка на выполненный Д1; не считать future checklist новым результатом |
| [Фактический отчёт Д1](week-17-participant3-day1-report.md) | Реализованная основа, SHA, точные tests/timeout/native gaps | Runtime подтверждён кодом; командная приёмка всё ещё открыта |
| [Draft index](../../contracts/drafts/README.md), [search](../../contracts/drafts/w17-geocoding.md), [resolve](../../contracts/drafts/w17-route-endpoints.md), [capabilities](../../contracts/drafts/w17-capabilities.md), [handoff/decisions](../../contracts/drafts/w17-config-handoff.md), все 19 JSON | Единственная исходная draft форма новых API | Не согласовано; фикстуры не live observation. Не создавать второй контракт |
| [README](../../README.md), [CONTRIBUTING](../../CONTRIBUTING.md), [CODEOWNERS](../../.github/CODEOWNERS), [PR template](../../.github/PULL_REQUEST_TEMPLATE.md) | Запуск, ограничения, роли, contract-first, review и Conventional Commits | Текущие разделы README актуальны; исторический учебный план ниже не переопределяет W17; отдельного W17 Issue пока нет |
| [OpenAPI guide](../api/openapi.md), [contracts README](../../contracts/README.md), [snapshot](../../contracts/openapi-v1.json) | Текущие HTTP paths/models/errors; Pydantic → export | Новых трёх paths **нет**; export перезаписывает snapshot, в этом этапе запрещён |
| [MVP](../../contracts/mvp-v1.md) и [mvp.py](../../backend/app/mvp.py) | DB analytical context, frozen response | `routing_data_pack=None`; совпадение graph не даёт права включить ML |
| [Scenario API](../../contracts/scenario-v1.md), [native boundary](../../contracts/scenario-routing-v1.md), [overlay draft](../../contracts/scenario-overlay-v1.md), [scenario examples](../../contracts/examples/) | Immutable graph/records/results, local gates, directed overlays, result header | HTTP API действует; overlay document сам по себе исторически proposed, не дополнительный endpoint |
| [Route result v2](../../contracts/route-result-v2.md), [diagnostics](../../contracts/route-risk-diagnostics-v1.md) | C++ statuses/objectives, zero/unreachable, precision и trace | Действующие инварианты; diagnostics — отдельный вход с собственной orchestration |
| [dev-mini manifest](../../data/sample/dev-mini/manifest.yaml), [nodes](../../data/sample/dev-mini/road_nodes.csv), [controls](../../data/sample/dev-mini/expected-routes.json) | Учебные 6 nodes / 12 directed edges, graph `dev-mini-v1` | Catalog labels synthetic; ML только в собственном trusted context |
| [Houston manifest](../../data/sample/osm-houston-downtown/manifest.yaml), [control](../../data/sample/osm-houston-downtown/expected-route.json) | Bbox, source identity, release `2026101201`, control 1082.754 m | Extract не весь город; node-ID control не является проверенным адресом |
| [EU release](../../data/packs/eu-nl-de-be-2024/routing/release.json), [source](../../data/packs/eu-nl-de-be-2024/routing/source.json), [controls](../../data/packs/eu-nl-de-be-2024/routing/control-routes.json), [routing README](../../data/packs/eu-nl-de-be-2024/routing/README.md) | Полный v2: 148844 states / 162787 edges, network `2026110803`, шесть controls | Не смешивать с offline sample или Eurostat analytics manifest; graph policy и snap policy — разные версии |
| [EU offline manifest](../../data/sample/eu-osm-offline/manifest.yaml), [analytics manifest](../../data/packs/eu-nl-de-be-2024/manifest.yaml) | Различие маленького sample и аналитического набора | Не заменяют identity полного v2 runtime |
| [EU source guide](../etl/demo-sources.md), [scenario rehearsal](../routing/scenario-rehearsal.md) | Закреплённые bytes, отдельный EU import, disposable startup/native/DB | Static preview не E2E; current URL rehearsal может пересчитывать result — UX изменение последующих дней |
| [Backend freeze md](../release/backend-freeze.md) и [JSON](../release/backend-freeze.json), [Router freeze md](../routing/router-freeze.md) и [JSON](../routing/router-freeze.json) | Scoped byte inventories и read-only checkers | W16 evidence; Backend уже ожидаемо расходится после Д1. Новые schemas/routing/diagnostics затронут также Router scope в Д2 |
| [DB freeze](../../database/docs/week-16-freeze.md), [W16 report](week-16-participant3-report.md), [release checklist](../release/week16-checklist.md) | Изолированная DB, revision, историческая RC проверка | Исторические counts/pending/Actions не текущий gate; release не следует автоматически из integrity |
| [settings](../../backend/app/settings.py), [pyproject](../../pyproject.toml), [lock](../../uv.lock), [workflows](../../.github/workflows/) | Env precedence, dependencies, actual test environment | `httpx2`, не привычный импорт `httpx`; Python 3.11–3.13; lock не обновлять без причины |
| [.env.example](../../.env.example), [Compose](../../compose.yml), [build](../../frontend/scripts/build.mjs), [workspace consumer](../../frontend/src/features/scenarios/scenario-workspace.js) | Текущий запуск и будущая граница frontend origin | GEOCODING_* пока не подключены; Compose absolute API и cloud build default ещё существуют. Same-origin proxy — Д3 |

### Удалённые факты и свежесть проверок

Повторно через GitHub connector: PR #68 открыт в Draft с parent SHA; поиск открытого W17 Issue пуст. На `78d48b1` check-runs `total_count=0`, PR-triggered workflow runs пусты. В ходе исследования `/actions/workflows` был отклонён allowlist (`INVALID_ARGUMENT`), enabled/disabled не установлено; историческое отключение из W16 не объявляется текущим доказанным статусом. Billing/runners/settings не менялись. Проверить CI на будущем runtime SHA отдельно.

При исследовании для этого плана выполнен короткий isolated набор **63 passed, 40 subtests passed**, 1.29 s, на неизменённых runtime bytes `78d48b1`: draft-data, contract/OpenAPI, fake routing adapter, EU/Houston guards, scenario routing guard, migration-readiness unit, ETL manifest и ML features. Native/DB/public network этим не доказаны.

Отчёт Д1 отдельно фиксирует 137 tests + 40 subtests, HTTP 31 passed, ETL/ML 51 + 4 subtests и 5 native skips на его SHA. Причина прежнего HTTP зависания локализована до application request в Windows `asyncio socketpair` внутри sandbox; в той же locked environment вне sandbox тест завершился. Эти результаты не пересчитываются как новая полная приёмка Д2.

## 4. Фактический Д1 и карта недостающей реализации

| Запланировано в Д1 | Фактически существует / код | Чем проверено | Чего не хватает для Д2 |
|---|---|---|---|
| Baseline и CI | Отчёт Д1, отдельный frozen venv, bounded HTTP reproducer | SHA/versions, завершённые HTTP tests, свежий короткий набор выше | Новый runtime baseline и native/live checks; CI results пока нет |
| Photon protocol/DTO | [geocoding.py](../../backend/app/geocoding.py): immutable DTO, context, async protocol/service | 74 offline geocoding cases в Д1 | API models, trusted context builder, DI/lifespan/controller |
| HTTP transport/normalizer | [photon.py](../../backend/app/geocoding_providers/photon.py): fixed `/api`, AsyncClient, Point→candidate | MockTransport, body/timeout/privacy fixtures | Реальный limited smoke; HTTP envelope mapping и observations |
| Cache/лимиты | TTL/LRU, context/query/lang/limit keys, single-flight, bounded in-flight, process limiter/cooldown | Fake clock, cancellation/deadline/recovery checks | Подключение одного экземпляра к app, cross-request HTTP tests, multiworker limitation в docs |
| Server config | `GeocodingSettings`, `geocoding_settings(explicit_mapping)`; default provider off | Config validation и env precedence tests | Explicit app startup wiring, env example/Compose propagation при будущей реализации |
| Demo catalog | Synthetic nodes 1/6, aliases, graph-bound, no provider fallback | Координаты сверены с CSV | Согласование labels; HTTP flow; отдельная demo snap policy |
| Три контракта | Draft markdown и 19 JSON; DTO не зарегистрированы в FastAPI | 23 draft-data checks, OpenAPI не изменён | Решения №1/№2; public models/handlers/fixtures; export только после них |
| Resolver | [routing.py](../../backend/app/routing.py): nearest min/Haversine, membership по ID | Существующие adapter/ETL tests | Нет bbox/max-distance policy; нет structured per-side rejection |
| Общая защита | Три независимые пары вызовов private resolvers | Поиск всех call sites ниже | Обязательная замена всех трёх, а не один новый endpoint |
| Capabilities | [catalog_rows](../../etl/data_packs.py), global health | Каталог не доказывает native/model/write readiness | Per-pack observers и отдельный handler; без fixture fallback |
| Team handoff | Документ и готовые тексты | Содержимое доступно в Git | Получение/одобрение не подтверждены; новых внешних решений нет |

### Точки изменения будущей реализации

| Место | Текущее поведение | Изменение Д2 / важная граница |
|---|---|---|
| [main.create_app](../../backend/app/main.py), settings | Registry/risk создаются при factory; geocoder не wired; global app создаётся при import | Lifespan создаёт/закрывает один async geocoding service; no provider search на import/startup/capabilities; injectable factories для tests |
| [v1 compare_routes](../../backend/app/api/v1/router.py) → `routing.compare_shortest_route` | Самостоятельно resolve A/Б, затем native/ML | Передавать policy/expected identity; общая validation до predict и shortest/risk-aware native call |
| [scenarios.run_scenario_route](../../backend/app/scenarios.py) | `_enabled`, scenario read/identity/edges, private resolvers, native, save success/unreachable | Scenario gates/identity остаются; endpoint validation до prediction/native/**save_result**; invalid endpoint не сохраняется |
| [route_diagnostics.calculate](../../backend/app/route_diagnostics.py) и `compare_diagnostics` | Свои private resolvers; `compare_diagnostics` может сохранять result | Та же функция до capture prediction/native, внешняя orchestration не сохраняет rejected input; не менять его собственный response shape |
| `routing.nearest_node`, `nearest_endpoint`, `_resolve_node`, `_resolve_destination` | Deterministic min, EU start/arrival set, ID membership; нет max distance | Не менять выбор ближайшего на search до связного пути; wrappers делегируют общей policy либо удалить независимый обход после замены callers |
| [Coordinate/RouteCompareRequest](../../backend/app/schemas.py) | По одной форме каждой стороны, canonical ID strings; float coercion может принять bool/string | Новый resolve требует настоящие JSON numbers, finite/range. Для существующих route inputs такой же pre-validation оформить как contract-conformance tightening, покрыть bool/string tests; не считать старое coercion отдельной поддержанной формой |
| [road graph producer](../../etl/providers/road_graph.py), [EU configuration](../../etl/eu_routing.py) | Physical endpoint → neutral start и весь sorted arrival set; проверяются hashes/config identity | Сохранять producer/loader semantics; полный graph materialize в отдельный output, не менять inputs |
| [risk wiring](../../backend/app/risk.py), [MVP](../../backend/app/mvp.py) | Trusted artifact admission, Houston approval, EU refusal; DB MVP null guard | Не снимать guards, не выполнять inference ради capabilities, не заполнять routing_data_pack |

Новых consumers search/resolve/capabilities в текущем frontend не найдено. Это dependency №2, не основание самостоятельно переработать UI в Д2.

## 5. Исполнимая последовательность: 420 минут без двойного учёта

T — начало будущего выполнения Д2. Для каждой строки в report записать done/pending/blocker, фактический SHA и результат проверки. Подготовка данного плана не расходует эти будущие интервалы.

| Интервал / время | Входы | Конкретные действия и затрагиваемые места | Зависимости / проверка / критерий готовности |
|---|---|---|---|
| T+0…20, **20 мин**, search | Этот план, Д1 drafts, ответы участников | Проверить чистую вершину/ancestry; создать реализационную ветку после plan commit; завести decision log будущего report, сверить вопросы §6 | №1/№2; нет ответов — pending, не fake accepted. Известны runtime baseline и активные blockers |
| T+20…40, **20 мин**, search | Draft search/capability, manifest metadata | Определить public query/response models, trusted pack/coverage context builder. Proposed modules `geocoding_api.py`, policy/context service; текущие schemas и catalog helper | Unknown pack 404 до provider; known missing coverage 503. Test context задаётся явно; bbox/provider URL не из query |
| T+40…60, **20 мин**, search | Д1 provider/service/settings | В main lifespan создать один service/transport в worker/event loop; закрыть при shutdown; DI для fixtures. Обновить server env example и только необходимые Compose env настройки для включения Photon | No HTTP при import/create_app; default off; startup/shutdown tests. Proxy/build URL остаются Д3 |
| T+60…100, **40 мин**, search | DTO и trusted context | Async GET handler, normalized q/lang/limit, serialize с response model; bbox pre/post filtering; demo path; типизированные ошибки передать общей HTTP границе | DB/native не требуются для поиска при наличии достоверной coverage metadata; tests unknown pack/invalid q не вызывают transport |
| T+100…120, **20 мин**, search | Handler и fixtures | Tests валидных/неоднозначных/empty, query/config errors, lifecycle и attribution; исправить найденное | Ready: fixture HTTP search + current contracts сохраняются. Этот блок проверяет search, не cache integration второй раз |
| T+120…135, **15 мин**, resolver | Данные №1, loaded snapshots, draft resolve | Зафиксировать `EndpointPolicy` и trusted registry, per-pack status/version/bbox/max-distance; expected identity; proposed `endpoint_policy.py` | Нет одобренных thresholds — inactive policy, fixtures с отдельной test version; live coordinate acceptance blocked |
| T+135…175, **40 мин**, resolver | Общая policy, существующие nearest functions | Реализовать pure validation/resolve A/Б: strict coordinates, bbox, deterministic nearest, Haversine distance, structured result; handler POST и explicit identity mismatch | No DB/native/predict/save; ровно та же snapshot identity. Boundary `distance == limit` принимается; выше — отказ |
| T+175…210, **35 мин**, resolver | Функция и result/errors | Подключить baseline, scenario, diagnostics; policy/expected context из app/HTTP, validation до inference/native/save. Убрать самостоятельный distance-free HTTP обход | Прямые POST с плохой coordinate дают тот же отказ. Node-ID/mixed и существующие orchestration/headers/guards сохранены |
| T+210…240, **30 мин**, resolver | Tiny graph и EU controls | Policy boundary/inside-bbox-far/strict numeric tests; все 3 orchestration paths, no native/predict/save assertions, mixed/zero/unreachable/EU target sets | №2 подтверждает EU; native fake обозначен. Не начинать C++ build в этом интервале |
| T+240…260, **20 мин**, capabilities | Registry, risk metadata, db/scenario gates | Bounded read-only observers; per-pack cached observations, причины и unknown для непроверенного. Proposed `capabilities.py` | Никаких inference/public search/import/dummy writes. Отсутствие DB/native не обрушает весь handler |
| T+260…280, **20 мин**, capabilities | Draft shape и observers | GET capabilities, response models; distinct routing/analytics/ML/scenario/geocoder/policy states; known partial 200, unknown 404 | Нельзя объявить model context/write готовыми по одному флагу конфигурации; catalog response shape не менять |
| T+280…300, **20 мин**, capabilities | Fixture matrix | API tests native down/DB down/model missing/EU releases/configured-not-probed/cooldown/policy inactive | Independent states/reasons, без скрытых side effects; errors не утекли из DB/provider |
| T+300…320, **20 мин**, resilience | Handlers и existing middleware | Общий mapping typed errors, ApiErrorEnvelope, 429 + Retry-After, X-Request-ID; expose relevant headers для cross-origin dev | Main/APIRouter responses явно описывают 429. Error/validation body и header request ID совпадают |
| T+320…330, **10 мин**, resilience | Provider privacy filter, server access logs | Редактировать q/query в обычном access logging только search path; сохранять path/status/request ID. Не выводить полный address в warnings/error details | Captured logs обычного logger/access logger не содержат адрес/URL query; provider-only filter недостаточен |
| T+330…350, **20 мин**, resilience | Д1 cache/limiter/clock | Проверить единый service между HTTP requests, cache isolation, cancellation/shutdown, cooldown и provider observations для capabilities | Не писать TTL/LRU заново; HTTP concurrent cases используют injected transport/clock; multiworker quota не заявлять общей |
| T+350…360, **10 мин**, resilience | Error/cache changes | Точечные recovery/cache/429/privacy tests и минимальные fixes | Ошибка не становится empty или cache hit; число upstream attempts доказано |
| T+360…380, **20 мин**, verification | Итоговые handlers/models и accepted decisions | Общая API/contract/guard regression, export OpenAPI только для реализованного принятого контракта, review diff и snapshot tests | Непринятая draft ветвь не включается как утверждённый API. Повторять только затронутые tests, не полный personal-DB suite |
| T+380…395, **15 мин**, verification | Уже готовый compiled module/full EU output | Настоящий native smoke/контроль Houston и EU states; module path/hash, counts/skips, file geometry для standalone smoke | Если среды нет — blocker; build prerequisites в отдельный резерв, не заменить native на fake pass |
| T+395…405, **10 мин**, verification | Проверенная открытая адресная пара №1, явная provider config | Manual bounded search → explicit candidates → resolve → C++ route по Houston; EU при готовой среде; команды и evidence без приватных адресов | ≤4 upstream attempts суммарно для одной пары на каждую готовую реальную территорию; без циклов retry, остановка на 429/timeout |
| T+405…420, **15 мин**, verification | Все results и decisions | Подготовить report/handoff №2, limitations/carryovers; Conventional Commit, push, ff integration; сохранить Draft PR | Нет secrets/model/raw/processed в staged. Пустой CI или pending review не green. День не объявлен принят, если обязательный flow не проверен |

Арифметика: search 20+20+20+40+20=**120**; resolver 15+40+35+30=**120**; capabilities 20+20+20=**60**; resilience 20+10+20+10=**60**; verification 20+15+10+15=**60**; всего **420**.

Не заложены скрытые часы на холодную установку tools, native build с нуля или ожидание внешних согласований. Эти prerequisites требуют готовности до старта либо явно выделенного недельного резерва. Без них за 7 ч достижим проверенный backend fixture candidate, но не полная совместная приёмка. Внедрение proxy/Frontend переработки/DB migrations не является способом «дозакрыть» блокеры Д2.

## 6. Решения до реализации: принятое, предлагаемое и блокирующее

**Подтверждено кодом/запросом:** C++ router, строковые node/edge IDs, точные snapshot identities, one mode per endpoint, текущие response shapes/zero/unreachable, immutable persisted reads, DB MVP/ML guards, server-controlled provider URL, explicit search, no Nominatim fallback.

**Подтверждено только как наличие основы:** async transport, cache/limiter, defaults и protocol Д1. Это не согласование публичного HTTP контракта или production readiness.

| Решение / вход | Предложение для Д2 | Владелец / статус / влияние |
|---|---|---|
| Search/resolve/capabilities wire shape | Сохранять существующие три drafts и §9 examples | №1/№2/№3, **pending**; несовместимую альтернативу не добавлять |
| `ready` vs `routing_ready` | Оставить `ready` = shortest по существующему ID flow; независимые capabilities | №2/№3, pending; `endpoint_policy=null` не запрещает старый ID shortest |
| Реальные адресные пары и coverage | По две пары Houston/EU с source, coordinates и snap measurements; demo labels отдельно | №1, **blocker live acceptance**; control IDs не подменяют адреса |
| Per-pack thresholds | Positive finite server values, versioned, доказаны controls/boundary cases; без universal fallback | №1+№2+№3, **blocker активации координатной policy** |
| Нет активной policy | Предлагается 503 `endpoint_policy_unavailable`, а не silent nearest; old node-ID routing остаётся | №2/№3, pending. Если не согласовано, новый live coordinate flow не включать; test policy только в fixtures |
| Endpoint business rejection | 422 с `details.reason_code=endpoint_rejected` и обеими сторонами resolution | №2/№3, pending; malformed schema 422 имеет `details.errors` |
| Identity resolve→route race | Optional `If-Routing-Graph-Version`, `If-Routing-Network-Release`, `If-Endpoint-Policy-Version`, одинаково 3 входам | №2/№3, pending. Не менять body молча; до выбора live claim о server race protection запрещён |
| Старый Scenario/Diagnostic network ID | Сохранить integer в действующих models; новые draft fields — canonical string; exact safe conversion лишь на старой границе | №2/№3, pending confirmation; derived node IDs никогда не JS Number |
| Strict coordinate numbers | Новые модели reject bool/string/nonfinite; общий before validator существующих route coordinates закрепляет schema numeric contract | №2/№3, review изменения acceptance; не расширять публичный wire shape |
| API base | Д2 существующий explicit local API origin; целевой `/api/v1` same-origin — Д3 | №2/№3, interface pending; proxy в Д2 не реализовать |

До T+20 зафиксировать фактические ответы с участником/временем/ссылкой. Если ответа нет — сохранять pending, продолжать независимые DTO/provider/policy tests, но не публиковать спорные handlers как принятые. Если решения задержались до конца дня, в report разделить code-ready candidate и blocked acceptance; сроки недельного vertical slice сдвигаются явно.

## 7. Search и runtime geocoding: конкретная граница

### 7.1 Параметры и response models

Цель: `GET /api/v1/geocoding/search?data_pack=dev-mini&q=Учебный%20терминал&lang=ru&limit=5`.

| Поле | Тип / обязательность / ограничения | Поведение |
|---|---|---|
| `data_pack` | required string, nonblank, ≤100, известный server catalog ID | Unknown 404; не default dev-mini и не зависеть от доступности DB catalog |
| `q` | required string, NFKC + trim/collapse spaces, 3…200 Unicode characters, без control chars | Empty/short/long/invalid →422 без transport; echo нормализованной строки |
| `limit` | optional int, default 5, 1…5 | Отдать не больше limit после safe dedupe/filter; не auto-select первого |
| `lang` | optional enum `en,ru,de,nl,fr`, default en | Передать provider; fallback на local label возможен по его правилам; отдельный cache key |

Response: `data_pack`, `query`, `provider`, `candidates`. Candidate: `id` (opaque namespace, ≤256), `label` (plain text ≤500), finite `lat/lon`, `source {provider,object_id,attribution,attribution_url}`, `coverage`, `synthetic`. Candidate ID не router node ID. API `{lat,lon}`; raw GeoJSON `[lon,lat]`. Public models extra-forbid, не случайный passthrough raw provider JSON.

Handler получает pack/coverage из server metadata, создаёт trusted immutable `GeocodingContext(data_pack,graph_version,coverage_version,bbox)`, затем вызывает **существующий** `GeocodingService.search(context,q,language,limit)`. `graph_version` — routing identity, не версия Eurostat analytics. Search не требует native или DB: когда graph не загружен, доверенную routing/coverage metadata можно получить из проверенных manifest/release, не объявляя routing ready. Если достоверной coverage metadata нет — 503 `coverage_unavailable` (предлагаемый reason), не мировой bbox и не пустой успех.

Photon получает backend bbox. Post-filter остаётся обязательным. Outside candidates в выбранном draft не выдаются; если после фильтра пусто — нормальный 200 empty. Внутри bbox кандидат ещё не разрешён для route: full corridor содержит большие пространства без сети.

### 7.2 Lifecycle и ошибки

Factory сохраняет текущие router/risk dependencies. В lifespan создаётся один geocoding service с явными settings/provider factory, в shutdown закрывается один раз. Поиск не выполняется при import, create_app, startup либо GET capabilities. Provider off означает отсутствие external search, но catalog dev-mini работает локально. На Д2 добавить env documentation и opt-in Compose env propagation без proxy/port/volume изменений.

Нормализацию Д1 не дублировать: Point validation, labels из name/street/house/city, exact OSM int64 string, provenance, stable fallback fingerprint и dedupe уже реализованы. Broken/all-invalid payload →typed bad response; valid `features:[]` →empty; частично плохие features фильтруются. Не угадывать координаты `(0,0)` и не вычислять graph IDs из OSM candidates.

429/local limiter отличаются `reason_code`, оба дают Retry-After и error envelope. Connect/5xx/timeout/malformed не становятся empty. Изменение query снимает выбранного candidate на UI; backend не принимает candidate cache token как разрешение обойти resolver.

### 7.3 Настройки: что уже в основе и что предлагается сохранить при подключении

| Настройка / ограничение | Есть в основе Д1 | Предложение для runtime Д2 / обоснование |
|---|---|---|
| Provider | `GEOCODING_PROVIDER=off`; photon/off | Сохранить opt-in, не включать public сеть неожиданно |
| URL | `https://photon.komoot.io`, только server origin HTTPS либо loopback HTTP; no credentials/path/query/fragment | Сохранить fixed `/api`, no user URL/redirects; self-host remote HTTP требует отдельного review, текущий parser его не разрешает |
| Timeout | `GEOCODING_TIMEOUT_SECONDS=5`, >0…10; connect ≤1 | Сохранить общий deadline 5 s, без скрытого retry; phase timeouts не заменяют total deadline |
| Body/features/results | 256 KiB / 50 raw features / service ≤5 | Сохранить bounded parsing; `Accept-Encoding: identity`, compressed response rejected |
| Cache | TTL 300 s, entries 256; empty min(30,TTL) | Volatile TTL/LRU, нет DB/Redis; ограничивает память и нагрузку demo |
| Key | Provider/config + pack/graph/coverage context + normalized q + lang + limit | Сохранить; смена policy/coverage version инвалидирует контекст, case-display echo не теряется |
| Limiter | `GEOCODING_RATE_LIMIT_RPS=1`, burst=1, single process | Сохранить для local single-worker; это наш budget, не опубликованная Photon quota |
| Cooldown | Retry-After seconds/date, 1…60 s, invalid/missing →2 s | Сохранить; failures не кэшируются как empty; cached successes quota не тратят |
| Concurrency | Single-flight одного key, bounded in-flight, shield shared task от одного cancelled waiter | Сохранить; разные keys ограничены общим limiter; no бесконечная очередь |
| UA | `FreightDisruptionRadar/0.0.0`, printable ASCII ≤200 | Сохранить identification; не выдумывать contact email |
| Precedence | process env > dotenv > default; explicit mapping bypasses оба | Tests получают explicit settings, личный dotenv не читают |
| Provider observations | Пока отдельного ready-state observer нет | Предложить cache observation на 60 s (monotonic), success/empty = observed available, 429 = cooldown, failures = unavailable; stale/unprobed = unknown; значение для review |

Наблюдения не заменяют проверку текущего запроса. Configured/unprobed Photon — unknown; explicit search может проверить доступность, а GET capabilities не запускает probe. Для нескольких workers/replicas in-memory limiter не даёт общую квоту: до такого deployment нужен gateway/shared limiter или иной provider, это вне Д2.

Обычные logs не содержат полный q, адрес, upstream body или credentials. Provider INFO URL уже редактируется, но новый GET search попадёт в access log Uvicorn: добавить targeted filter/formatter для search path, path/status/request ID оставить. Validation errors не включают raw input. Proxy access privacy передать Д3.

### 7.4 Photon условия и dev-mini

23.11.2026 перепроверены [официальный README, demo server](https://github.com/komoot/photon#demo-server) и [официальное API](https://github.com/komoot/photon/blob/master/docs/api-v1.md). Public demo допускает умеренное использование, ограничивает чрезмерную нагрузку, не гарантирует availability или стабильность. Числовая официальная квота не опубликована. Для постоянной нагрузки нужен отдельный собственный/договорный provider. Чтение этих условий не подтверждает живую сеть. Public Nominatim не подключается автоматически.

Dev-mini: «Учебный терминал A» → node `1`, `29.75,-95.4`; «Учебный терминал Б» → node `6`, `29.75,-95.34`; graph `dev-mini-v1`. Неизвестная строка →empty без external search. `synthetic=true` и attribution обязательны. Labels/aliases ещё ждут №1. Demo policy отдельная: Houston bbox/threshold на учебный graph не переносить.

## 8. Endpoint policy и общая защита baseline/scenario/diagnostics

### 8.1 Identity и per-pack policy

`POST /api/v1/route-endpoints/resolve`: required `data_pack`, `graph_version`, canonical positive signed-int64 **string** `network_release_id`, nonblank `endpoint_policy_version`, `origin`/`destination` Coordinate. Поисковые labels, address strings, arbitrary provider URL, client threshold и candidate IDs сюда не передаются. Node-ID ввод остаётся в текущем routes/compare, не добавляется вторым несовместимым вариантом нового draft resolve.

Server policy содержит pack, coverage bbox, max snap distance, status и собственную version. Версия `osm-motor-vehicle-major-roads-v2` описывает **graph construction policy**, она не становится автоматически endpoint snap policy. Expected identity сравнивается с одним захваченным loaded snapshot и активной policy до расчёта; mismatch →409. Known pack без snapshot →503, unknown →404. Невалидный request →422 до native/save.

| Pack | Проверенная территория/identity | Предел привязки / статус |
|---|---|---|
| `dev-mini` | Nodes lon −95.40…−95.34, lat 29.75…29.77, graph `dev-mini-v1`; synthetic, не реальный Houston extract | Активный threshold **не принят**. На fixtures отдельная test policy, exact catalog coordinates дают 0 m; для live нужна отдельная явно принятая demo policy |
| `osm-houston-downtown` | Manifest bbox `[−95.377,29.748,−95.365,29.758]`, graph `osm-houston-downtown-20261012`, network `2026101201` | 500 m — только гипотеза W17. До адресов/boundary measurements/решения №1 не активировать |
| `eu-nl-de-be-2024` | Full v2 graph `eu-osm-corridor-20261108-56f41ba47f7c-v2`, network `2026110803`; source corridor bbox `[4.3,49.9,8.9,52.0]` | 1000 m — только fixture hypothesis Д1; Duisburg control **508.33743996364376 m** уже исключает общий лимит 500 m. Final value pending |

Не извлекать production threshold автоматически из connector setting `25000`, расстояния control или bbox diagonal. №1 передаёт открытые адреса, граничные/далёкие точки и measurements; №3 рассчитывает расстояния текущим resolver, №2 проверяет допустимые EU states. До решения server policy inactive/null; proposed 503 `endpoint_policy_unavailable`, без silent unrestricted nearest для coordinates. Это меняет доступность старого coordinate flow и потому явно требует решения №2, не маскируется под сохранение всей старой семантики.

На unit/API fixtures допустим положительный test threshold, например 100 m на маленьком generated graph, с версией `test-snap-v1`. Это **не** значение любого production pack. Активную runtime policy включать только после принятия конкретных values/coverage/version. Node-ID requests не нуждаются в max snap distance, поскольку исходной coordinate у них нет.

### 8.2 Общий алгоритм и интерфейс

Предлагаемый модуль `backend/app/endpoint_policy.py` (в этом этапе не создаётся):

```python
def validate_and_resolve_endpoints(
    snapshot,
    request,
    policy,
    *, expected_identity=None,
) -> EndpointResolution:
    ...
```

Функция pure: без DB, public network, native routing, risk prediction и сохранения. Возвращает обе endpoint resolutions либо typed identity/policy/input failure. Числовые graph IDs внутри Python — точные int, наружу decimal strings. HTTP adapters одинаково преобразуют failures в envelope. Базовые entry points принимают policy/expected identity явно либо из одного trusted app registry, а не из query/body клиента. Внутренние direct calls без policy не получают небезопасный координатный fallback.

Последовательность:

1. Проверить request shape, известный pack/loaded snapshot, expected graph/network/policy identity. Capture один snapshot на запрос; не перечитывать registry между resolve и native call.
2. Для каждой стороны: ровно ID либо coordinate. ID — canonical signed-int64 string и membership в этом snapshot; не применять coordinate threshold к ID.
3. Coordinate — JSON int/float, исключить bool/numeric string/NaN/Infinity, lat [−90,90], lon [−180,180]. Проверка до Pydantic coercion, чтобы нельзя было потерять исходный тип. Ошибки не содержат raw input.
4. Для coordinate нужна активная доверенная policy. Проверить bbox с включённой границей. Bbox rejection →`outside_coverage`; не считать inside доказательством дороги.
5. Для обычного snapshot выбрать ближайший node тем же min(distance,node_id). Для EU выбрать ближайшую **physical endpoint group** по distance к start_node и physical_node_id, origin = neutral start, destination = весь `arrival_node_ids`, включая neutral.
6. Рассчитать Haversine distance к выбранному endpoint; сравнить **неокруглённое** значение с pack threshold. `distance <= max` проходит, выше →`snap_distance_exceeded`. UI rounding не влияет на решение.
7. На rejected side `valid=false`, пригодных `node_ids=[]`, reason обязателен; диагностические snapped/distance допустимы при distance rejection. На accepted side reason=null. Вернуть обе стороны; общий valid = обе valid.
8. Resolve сам путь не ищет. В маршруте после успешной проверки выполнить существующий native call на том же snapshot. Отсутствие пути — прежний unreachable, а не повторный поиск «более удачного» endpoint.

Совпавшие physical endpoints разрешены: neutral source включён в destination target set, поэтому native даёт корректный zero path. Нельзя заранее создавать LineString из двух одинаковых координат, исключать neutral state или reject same point.

### 8.3 Полнота вызовов и сохранение контрактов

| Вход | Где обязательна общая функция | Что сохранить / проверить |
|---|---|---|
| Новый resolve | После lookup snapshot/policy/identity | No native/inference/save; 200 valid или 422 detailed endpoint rejection; native отсутствует — привязка сама по себе возможна |
| `POST /routes/compare`, baseline | В `compare_shortest_route` до `risk_service.predict` и registry shortest/compare | Старые ID-only requests, coordinate/mixed, lowercase envelope, текущий response v2 |
| `POST /routes/compare` с scenario_id | В `run_scenario_route` после необходимых scenario gates/identity, до prediction/native/save_result | Нельзя обойти policy прямым POST; invalid endpoint не даёт result ID/row; existing Origin/APP_ENV/write gates остаются |
| `POST /routes/compare-diagnostics`, baseline/scenario | В `route_diagnostics.calculate` до captured prediction и `compare_diagnostics` native; controller сохраняет только после valid result | Свой diagnostic schema, scenario/base-only traces, отсутствие сохранения rejected request; не сводить этот API к обычному compare shape |
| Saved result GET | **Не пересчитывать** endpoint по новой policy | Исторический immutable response остаётся доступным по двум UUID; no inference/native/new result |
| Scenario creation / resolve-edges | Существующие graph/edge/polygon gates | Там нет A/Б, не навязывать coordinate resolver полигону/edge IDs. Physical road closure expansion — не задача Д2 |

Zero response: metrics 0, edges пусты, geometry null; safest без risk_context остаётся unavailable по текущему контракту. Baseline unreachable —404. Scenario unreachable сохраняется по текущему API и возвращает `X-Scenario-Result-ID` также через exception headers; diagnostics сохраняет собственную модель status/branches. Невалидные endpoints не должны ни сохраняться как unreachable, ни получать «успешный» диагностический result.

Для resolve→route identity race предпочтение drafts — optional `If-Routing-*` headers. При их принятии: одинаковый parsing/validation во всех трёх route входах; malformed →422, несовпадение →409 до predict/native/save; отсутствие сохраняет legacy ID mode и текущую проверку coordinates по policy. Отдельно открыть доступ headers для cross-origin dev. До согласования не вводить header contract как уже действующий; UI сверяет response graph_version/clears stale result, но это не полноценная server race защита.

Старый ScenarioCreate и DiagnosticContext содержат numeric network release. Не переводить всю историческую persistence/schema в strings: новый API сериализует строкой, старый boundary конвертирует только canonical safe value и сравнивает с server integer без округления. Full signed node/edge IDs не приводятся к JS Number ни при каких условиях.

## 9. Capabilities: независимые наблюдения

Цель: `GET /api/v1/data-packs/{id}/capabilities`, без body/provider URL и без побочных операций. Использовать draft shape `id,ready,graph,coverage,endpoint_policy,capabilities`; существующий `GET /data-packs` не менять. `ready` означает только базовый shortest по поддерживаемому ID вводу; policy null может запретить coordinates, не лишая ID shortest.

Общие states: `ready` (reasons=[]), `unavailable` (dependency down), `unsupported` (в этом контексте не поддерживается), `unknown` (не проверено). Последние три требуют reason code/message. DB dependency наблюдается отдельно внутри сервиса, но новый публичный top-level database field без review не изобретать.

| Область | Положительное доказательство | Недоступность / unknown / ограничения |
|---|---|---|
| Graph/routing | Nonempty snapshot и совпавшая manifest identity; реально доступные необходимые native методы и сохранённый per-pack self-check | Не вызывать global `check_native_ready` всех packs ради одного GET. Отсутствие одного pack не скрывает другой. Если geometry source принудительно PostGIS, её DB dependency также нужна для полного route response |
| DB | Bounded read-only connection/readiness/schema observation с отдельным timeout | DB config ≠ доступность/правильный импорт. Не выводить URL/exception; down влияет на analytics/scenarios и нужную geometry, а не на независимый file graph |
| Analytics dev/Houston | Есть доказанный совместимый сохранённый context/period | Наличие tables или dev-mini не даёт Houston analytics; context не проверен →unknown/missing, routing_data_pack остаётся null |
| Analytics EU | Pinned release metadata/mapping/completeness подтверждены bounded metadata probe | Не вызывать полный `international.snapshot()` с GeoJSON на каждый GET; при отсутствии минимального preflight оставить unknown либо known missing, не fake ready |
| ML dev-mini | Trusted bundle metadata и совместимый feature/context observation | Без hazard/impact context нельзя обещать успешное predict; model present, context unknown →`risk_context_required`. Inference не запускается |
| ML Houston/EU | Houston существующая approval policy без обхода; EU unsupported | Не обучать/одобрять модель ради flags; `houston_model_not_approved`, `eu_ml_not_validated` |
| Scenario read/write | Existing APP_ENV/write/origin gates плюс доступная схема и нужные permissions | `_enabled` применяется и к GET, не путать чтение с публичным доступом. Read-only privileges metadata не доказывает успешность всех triggers/transactions; без доказательства write →unknown, dummy insert запрещён |
| Scenario blocking | Routing и callable `scenario_path`, допустимый persistence/API контекст | Наличие старых native shortest методов недостаточно; manual risk отдельно, EU не получает US risk |
| Geocoding | Demo catalog bound к snapshot; Photon configured плюс недавний исход реального search | Provider off →unavailable; configured/unprobed или stale →unknown; success/empty подтверждают только доступность provider, не пригодность адреса для route; 429/cooldown и failures объясняются |
| Endpoint policy | Активная policy соответствует pack/coverage/version и одобрена | Unapproved draft/null не даёт включить адресный route flow; причины не скрывать за graph ready |

Предложение реализации: per-pack observers и небольшая immutable observation snapshot; DB/metadata probes с total budget не более 1 s, cache 10 s, значения **для review**, при timeout соответствующая область unavailable/unknown. Не делать тяжёлый scan большого EU graph каждый GET. Native self-check предпочтительно записать после уже существующей загрузки/явного preflight и переиспользовать; GET не материализует новый graph.

Known pack с частично недоступной средой →200 с независимыми причинами. Unknown →404. Corrupt configuration, из-за которой нельзя построить честный общий ответ, →503; ошибка только geocoder configuration должна отразиться в его области и не скрывать доступный routing. Наблюдения не гарантируют будущую операцию: каждый route/search/scenario снова проверяет зависимости.

В tests отключать по одной dependency и их комбинации: native отсутствует, DB отсутствует, bundle отсутствует, feature context missing, scenario writes disabled, неправильный Origin, EU import missing/mismatched, provider unprobed/429/failure, policy inactive. Captured mocks должны доказать **0 вызовов predict/import/train/public search/save_result** на GET capabilities.

## 10. Проекты JSON contracts для согласования

Все examples ниже скопированы из существующего draft набора Д1; они не являются новым действующим API или реальным HTTP outcome. Для runtime сначала завершить решения §6. EU success требует принятой policy; здесь используется только test configuration. На HTTP error X-Request-ID должен совпасть с error.request_id.

### 10.1 Capabilities

`GET /api/v1/data-packs/eu-nl-de-be-2024/capabilities`

**200: full EU graph, analytics отсутствует; policy 1000 m только test hypothesis.** [Исходный fixture](../../contracts/drafts/examples/w17-capabilities-eu-partial.json).

```json
{
  "id": "eu-nl-de-be-2024",
  "ready": true,
  "graph": {
    "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
    "network_release_id": "2026110803",
    "policy_version": "osm-motor-vehicle-major-roads-v2"
  },
  "coverage": {
    "bbox": [
      4.3,
      49.9,
      8.9,
      52.0
    ],
    "kind": "major-road-corridor",
    "synthetic": false,
    "note": "BBox не гарантирует доступ к сети или связность"
  },
  "endpoint_policy": {
    "version": "w17-eu-draft-1",
    "status": "draft",
    "max_snap_distance_m": 1000.0,
    "distance_metric": "haversine-to-endpoint",
    "destination_mode": "arrival-state-set"
  },
  "capabilities": {
    "routing": {
      "state": "ready",
      "reasons": []
    },
    "analytics": {
      "state": "unavailable",
      "reasons": [
        {
          "code": "eu_releases_missing",
          "message": "Нужен полный импорт EU sources"
        }
      ]
    },
    "ml": {
      "state": "unsupported",
      "reasons": [
        {
          "code": "eu_ml_not_validated",
          "message": "Нет принятой EU модели"
        }
      ]
    },
    "scenarios": {
      "read": {
        "state": "ready",
        "reasons": []
      },
      "write": {
        "state": "ready",
        "reasons": []
      },
      "blocking": {
        "state": "ready",
        "reasons": []
      },
      "manual_risk": {
        "state": "unsupported",
        "reasons": [
          {
            "code": "risk_context_unavailable",
            "message": "EU risk override недоступен"
          }
        ]
      }
    },
    "geocoding": {
      "state": "unknown",
      "reasons": [
        {
          "code": "provider_not_probed",
          "message": "Сеть Photon ещё не проверена"
        }
      ],
      "provider": "photon",
      "mode": "explicit-search"
    }
  }
}
```

**404: GET для missing-pack.** [Исходный fixture](../../contracts/drafts/examples/w17-capabilities-unknown-pack-404.json).

```json
{
  "error": {
    "code": "not_found",
    "message": "Unknown data pack",
    "details": {
      "reason_code": "unknown_data_pack",
      "data_pack": "missing-pack"
    },
    "request_id": "w17-cap-404"
  }
}
```

**503: нельзя построить честный capability ответ.** [Исходный fixture](../../contracts/drafts/examples/w17-capabilities-configuration-503.json).

```json
{
  "error": {
    "code": "service_unavailable",
    "message": "Capabilities are temporarily unavailable",
    "details": {
      "reason_code": "capability_configuration_invalid",
      "data_pack": "dev-mini"
    },
    "request_id": "w17-cap-503"
  }
}
```

### 10.2 Search

`GET /api/v1/geocoding/search?data_pack=dev-mini&q=Учебный%20терминал&lang=ru&limit=5`

**200: учебный каталог, реальные узлы synthetic graph.** [Исходный fixture](../../contracts/drafts/examples/w17-geocoding-demo-search.json).

```json
{
  "data_pack": "dev-mini",
  "query": "Учебный терминал",
  "provider": "demo-catalog",
  "candidates": [
    {
      "id": "demo:dev-mini:1",
      "label": "Учебный терминал A · синтетический объект",
      "lat": 29.75,
      "lon": -95.4,
      "source": {
        "provider": "demo-catalog",
        "object_id": "1",
        "attribution": "Freight Disruption Radar synthetic fixture",
        "attribution_url": null
      },
      "coverage": "inside",
      "synthetic": true
    }
  ]
}
```

**200: вымышленный Photon normalization fixture, НЕ проверенный адрес Houston.** [Исходный fixture](../../contracts/drafts/examples/w17-geocoding-photon-synthetic-fixture-search.json).

```json
{
  "data_pack": "osm-houston-downtown",
  "query": "Fixture Houston address",
  "provider": "photon",
  "candidates": [
    {
      "id": "photon:N:123456",
      "label": "Fixture Houston address, Houston, US",
      "lat": 29.753,
      "lon": -95.371,
      "source": {
        "provider": "photon",
        "object_id": "N:123456",
        "attribution": "© OpenStreetMap contributors",
        "attribution_url": "https://www.openstreetmap.org/copyright"
      },
      "coverage": "inside",
      "synthetic": false
    }
  ]
}
```

**200: q=zzzz-no-such-demo-object, нет кандидатов.** [Исходный fixture](../../contracts/drafts/examples/w17-geocoding-empty-search.json).

```json
{
  "data_pack": "dev-mini",
  "query": "zzzz-no-such-demo-object",
  "provider": "demo-catalog",
  "candidates": []
}
```

**422: q=ab, без provider call.** [Исходный fixture](../../contracts/drafts/examples/w17-geocoding-invalid-query-422.json).

```json
{
  "error": {
    "code": "invalid_request",
    "message": "Query must contain 3 to 200 characters",
    "details": {
      "reason_code": "invalid_query",
      "field": "q"
    },
    "request_id": "w17-search-422"
  }
}
```

**429: допустимый real-pack search; HTTP Retry-After: 2.** [Исходный fixture](../../contracts/drafts/examples/w17-geocoding-rate-limited-429.json).

```json
{
  "error": {
    "code": "rate_limited",
    "message": "Address search is temporarily rate limited",
    "details": {
      "reason_code": "provider_rate_limited",
      "provider": "photon",
      "retry_after_seconds": 2
    },
    "request_id": "w17-search-429"
  }
}
```

**503: допустимый real-pack search, upstream deadline.** [Исходный fixture](../../contracts/drafts/examples/w17-geocoding-timeout-503.json).

```json
{
  "error": {
    "code": "service_unavailable",
    "message": "Address service is unavailable; use coordinates or retry",
    "details": {
      "reason_code": "geocoder_timeout",
      "provider": "photon",
      "retryable": true
    },
    "request_id": "w17-search-503"
  }
}
```

### 10.3 Resolve

`POST /api/v1/route-endpoints/resolve; Content-Type: application/json`

**Request: expected identity и исходные координаты, не node IDs.** [Исходный fixture](../../contracts/drafts/examples/w17-route-endpoints-request.json).

```json
{
  "data_pack": "eu-nl-de-be-2024",
  "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
  "network_release_id": "2026110803",
  "endpoint_policy_version": "w17-eu-draft-1",
  "origin": {
    "lat": 51.94,
    "lon": 4.435
  },
  "destination": {
    "lat": 51.4546,
    "lon": 6.7803
  }
}
```

**200: Rotterdam → Duisburg, тестовая policy 1000 m, весь target set.** [Исходный fixture](../../contracts/drafts/examples/w17-route-endpoints-eu-resolved.json).

```json
{
  "data_pack": "eu-nl-de-be-2024",
  "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
  "network_release_id": "2026110803",
  "endpoint_policy_version": "w17-eu-draft-1",
  "valid": true,
  "origin": {
    "valid": true,
    "input": {
      "lat": 51.94,
      "lon": 4.435
    },
    "snapped": {
      "lat": 51.93924,
      "lon": 4.4293618
    },
    "snap_distance_m": 395.6336704849355,
    "max_snap_distance_m": 1000.0,
    "physical_node_id": "10020927641",
    "node_ids": [
      "712655440475846078"
    ],
    "mode": "neutral-origin",
    "reason": null
  },
  "destination": {
    "valid": true,
    "input": {
      "lat": 51.4546,
      "lon": 6.7803
    },
    "snapped": {
      "lat": 51.4501297,
      "lon": 6.7787643
    },
    "snap_distance_m": 508.33743996364376,
    "max_snap_distance_m": 1000.0,
    "physical_node_id": "79526894",
    "node_ids": [
      "5583644712853929487",
      "7904885825345580306"
    ],
    "mode": "arrival-state-set",
    "reason": null
  }
}
```

**422: origin вне bbox, destination валиден.** [Исходный fixture](../../contracts/drafts/examples/w17-route-endpoints-snap-rejected-422.json).

```json
{
  "error": {
    "code": "invalid_request",
    "message": "Origin is outside the supported territory",
    "details": {
      "reason_code": "endpoint_rejected",
      "resolution": {
        "data_pack": "eu-nl-de-be-2024",
        "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
        "network_release_id": "2026110803",
        "endpoint_policy_version": "w17-eu-draft-1",
        "valid": false,
        "origin": {
          "valid": false,
          "input": {
            "lat": 0,
            "lon": 0
          },
          "snapped": null,
          "snap_distance_m": null,
          "max_snap_distance_m": 1000.0,
          "physical_node_id": null,
          "node_ids": [],
          "mode": "neutral-origin",
          "reason": {
            "code": "outside_coverage",
            "message": "Точка A вне территории"
          }
        },
        "destination": {
          "valid": true,
          "input": {
            "lat": 51.4546,
            "lon": 6.7803
          },
          "snapped": {
            "lat": 51.4501297,
            "lon": 6.7787643
          },
          "snap_distance_m": 508.33743996364376,
          "max_snap_distance_m": 1000.0,
          "physical_node_id": "79526894",
          "node_ids": [
            "5583644712853929487",
            "7904885825345580306"
          ],
          "mode": "arrival-state-set",
          "reason": null
        }
      }
    },
    "request_id": "w17-resolve-422"
  }
}
```

**409: тот же request со старой graph_version.** [Исходный fixture](../../contracts/drafts/examples/w17-route-endpoints-stale-identity-409.json).

```json
{
  "error": {
    "code": "context_conflict",
    "message": "Graph identity changed; reload capabilities",
    "details": {
      "reason_code": "graph_identity_mismatch",
      "data_pack": "eu-nl-de-be-2024",
      "expected": {
        "graph_version": "old-version",
        "network_release_id": "2026110803"
      },
      "actual": {
        "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
        "network_release_id": "2026110803"
      }
    },
    "request_id": "w17-resolve-409"
  }
}
```

**503: известный EU pack без loaded routing snapshot.** [Исходный fixture](../../contracts/drafts/examples/w17-route-endpoints-graph-unavailable-503.json).

```json
{
  "error": {
    "code": "service_unavailable",
    "message": "Routing snapshot is not loaded",
    "details": {
      "reason_code": "graph_not_loaded",
      "data_pack": "eu-nl-de-be-2024",
      "retryable": false
    },
    "request_id": "w17-resolve-503"
  }
}
```

### 10.4 Дополнительные cases и правила полей

Дополнительные capability fixtures: [dev-mini](../../contracts/drafts/examples/w17-capabilities-dev-mini.json), [Houston](../../contracts/drafts/examples/w17-capabilities-osm-houston-downtown.json), [native missing](../../contracts/drafts/examples/w17-capabilities-native-missing.json), [DB missing](../../contracts/drafts/examples/w17-capabilities-database-missing.json), [EU import mismatch](../../contracts/drafts/examples/w17-capabilities-eu-import-mismatch.json). Они показывают частичную среду, не пять доказанных deployments.

Полные types/required/nullability/limits остаются в трёх [draft спецификациях](../../contracts/drafts/README.md). Дополнительно для исполнения:

- Все обязательные nullable поля присутствуют явно. Не отправлять omitted вместо null или наоборот без contract review.
- New network_release_id — canonical positive int64 string; node/edge/physical IDs — canonical signed int64 string. Candidate ID — opaque namespace, не numeric router ID.
- Resolve `graph_version`, `endpoint_policy_version` — nonblank ≤200; expected identity и error expected/actual не содержат server paths/credentials.
- `snapped` — coordinate либо null; distance — finite ≥0 либо null; threshold — finite positive при существующей policy. `node_ids` — весь пригодный target set либо пусто при отказе.
- Per-side `reason` — null для accepted, object code/message для rejected; request validation errors используют существующий `details.errors`.
- Inside-bbox/far rejection сохраняет тот же 422 envelope, `reason.code=snap_distance_exceeded`, diagnostic distance и пустые node_ids. Значения измеряются на tiny graph fixture, не выдумываются для Houston.
- При отсутствующей policy предлагается 503 с reason_code `endpoint_policy_unavailable`, data_pack и retryable=false; при отсутствующей достоверной coverage metadata search —503 `coverage_unavailable`. Это **предложения**, нуждающиеся в принятии с №2; не старые существующие error codes.
- 429 body `error.code=rate_limited`, reasons local_rate_limited/provider_rate_limited; main mapping пока не знает этого нового кода, его нужно явно добавить при реализации.

## 11. Матрица ошибок и проверок

### 11.1 Ожидаемые HTTP outcomes

| Условие | HTTP / reason / headers | Что обязательно не происходит |
|---|---|---|
| Valid/ambiguous address | 200, список 1…5 candidates, явный выбор клиента | Нет auto-route по первому result |
| Unknown address / valid provider empty / всё outside после фильтра | 200, candidates=[] | Нет выдуманного candidate и retry storm |
| Empty/short/long/control q, invalid lang/limit | 422 invalid_request; invalid_query либо schema details | Нет upstream call/cache record |
| Unknown pack | 404 unknown_data_pack | Нет default/fallback на dev-mini |
| Known pack missing snapshot для resolve | 503 graph_not_loaded | Нет substitute graph/native call |
| Missing coverage или active policy | Proposed 503 coverage_unavailable / endpoint_policy_unavailable | Нет unchecked coordinate route |
| Stale graph/network/policy | 409 context_conflict с expected/actual | Нет predict/native/save |
| Out-of-range/nonfinite/bool/string coordinates | 422 invalid_request | Нет coerced bool/string, native/save |
| Coordinate outside bbox | 422 endpoint_rejected / outside_coverage | Нет дальнего snapped узла как valid |
| Coordinate inside bbox, distance > limit | 422 endpoint_rejected / snap_distance_exceeded | Нет поиска другого node ради маршрута |
| Distance точно равна limit / точка на bbox boundary | Допустимый endpoint | Нет округления перед сравнением и произвольного epsilon расширения policy |
| Native unavailable при valid endpoints | Resolve может 200; calculate 503 | Нет Python route fallback |
| Valid endpoints, no path | Baseline/scenario прежний unreachable; diagnostics собственный status contract | Нет переименования в snap failure; scenario header/result сохранены по контракту |
| Own limiter / upstream 429 | 429 rate_limited, Retry-After integer, X-Request-ID | Нет sleep queue/hidden retry/empty success |
| Upstream timeout/connect/5xx | 503 reason geocoder_timeout/geocoder_unavailable, retryable | Нет private exception/upstream body в envelope |
| Malformed/oversized/all-invalid provider response | 503 geocoder_bad_response | Нет `(0,0)`, malformed empty cache |
| Bad browser origin для scenario | Прежний 403 forbidden | Новая validation не ослабляет access gate |
| EU ML / непринятый Houston model / DB MVP legacy ML | Существующие запреты | Capabilities/search не снимают compatibility guards |

### 11.2 Обязательные test cases и уровень доказательства

Предлагаемые новые test files (создаются только при исполнении Д2): `backend/tests/test_geocoding_api.py`, `backend/tests/test_route_endpoints.py`, `backend/tests/test_data_pack_capabilities.py`. Новые assertions orchestration добавить также в существующие scenario/diagnostics tests, если там нужные fixtures; не размножать одинаковый provider normalizer test.

| Группа | Cases | Доказательство / критерий успеха |
|---|---|---|
| Offline provider foundation | Два кандидата, large +/- int64, fallback fingerprint, malformed root/geometry/coords, empty, dedupe/attribution | Existing `test_geocoding.py`; fake transport, не live provider |
| Search HTTP | Valid/ambiguous/unknown address, missing/blank/long q, normalized echo, lang/limit, unknown pack, bbox pre/post-filter, synthetic demo | Правильный response model/envelope, 0 transport calls для invalid/demo, ≤5 candidates |
| Failures/recovery | Timeout, upstream/local 429, Retry-After seconds/date/missing/huge, connect/5xx/malformed/oversized, успешный retry после cooldown | One attempt; failures не cached; единый request ID/body/header и privacy |
| Cache/concurrency HTTP | Hit/miss/expiry, positive/negative TTL, pack/graph/coverage/lang/limit separation, same-key single-flight, cross-key limiter, cancelled waiter, shutdown | Один lifespan service между запросами; точный upstream call count с fake clock |
| Resolver geometry | bbox edges, just outside, inside-far, zero snap, ровно threshold и чуть больше, deterministic tie | Fixture coordinates/distance вычисляются, production threshold не подменяется test policy |
| Numeric/identity | Missing/extra fields, bool/string, NaN/Infinity, ranges, stale graph/network/policy, canonical int64 strings | 422/409 до любой compute/save. Nonstandard JSON NaN/Infinity подавать raw content, а не через strict JSON encoder |
| Input modes | ID/ID, coord/coord, ID/coord, coord/ID, same endpoint, explicit unknown ID | Старый valid node-ID flow проходит без max snap distance; mixed проверяет координатную сторону |
| EU | Neutral origin; destination entire sorted target set, neutral включён; signed IDs; same physical point; шесть directions controls | Unit/ETL producer checks и отдельно true compiled native. Нельзя отправить только node_ids[0] |
| Three boundaries | Один rejected coordinate request через baseline/scenario/diagnostics; direct POST без resolve | Одинаковый policy reason; counters predict/native/save =0; existing gates проверяются отдельно |
| Zero/unreachable/persistence | Null geometry/нулевые metrics; valid endpoints unreachable; scenario result header на success/404; immutable GET после смены policy | Mocked store для unit; live persistence требует disposable DB и отдельного статуса |
| Capabilities | Partial native/DB/model/features/scenario permissions/EU import/provider/policy states | Нет false ready, нет global failure вместо независимых областей, нет inference/search/import/save side effects |
| Guards | DB MVP null, EU 503, Houston unapproved, scenario direct-call orchestration guard | Existing regression tests сохраняются; не обойти guards ради vertical slice |
| OpenAPI | Новые paths/models/429/headers и текущие схемы остальных APIs | Pydantic source, accepted contract fixtures, reviewed export diff и snapshot tests |
| True native smoke | Реальный `.pyd/.so`, version/hash/path, CTest nonzero tests, Houston control, full EU target sets/zero | Counts/skips записаны; fake/skip не проходит этот gate |
| Limited manual live | Проверенные открытые адреса №1 → Photon → candidates → resolve → native route | Дата/provider/config/snapshot/policy IDs и наблюдаемые HTTP outcomes; fixture не заменяет result |

Backend scenario unit tests используют mocked persistence, а не личную БД. Для проверки настоящих rows/immutable GET нужен новый disposable DB/project со свободными портами, документированным явным URL и отдельным evidence; основная DB репетиция остаётся Д4. Не выполнять полный suite с унаследованным DATABASE_URL.

## 12. Точные команды будущего выполнения и требования к среде

### 12.1 Чистый locked setup и bounded runner

Работать из корня **будущего чистого implementation checkout**, без `.env`; Python 3.11.7 либо поддерживаемая 3.11–3.13, uv, Git. Frontend tests при совместном review — Node 24, не произвольный host Node. DB/native/live prerequisites проверяются отдельно. Не копировать build/model artifacts предыдущего checkout как доказанные новые результаты.

```powershell
git status --porcelain=v1
git rev-parse HEAD
python --version
uv --version
$env:UV_PROJECT_ENVIRONMENT = Join-Path (Get-Location) 'build/w17-day2-venv'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
uv sync --frozen --all-extras
if ($LASTEXITCODE -ne 0) { throw 'Locked setup failed; do not change lock to bypass it' }
uv run --frozen --no-sync python -c "import sys,importlib.metadata as m; print(sys.executable); print({k:m.version(k) for k in ['fastapi','starlette','anyio','httpx2','pydantic','pytest']})"
```

Следующий runner создаётся **в будущем Д2** в игнорируемом build; он не входит в runtime/staged files. Окружение child изолировано, dotenv очищается до импорта API tests, вывод содержит только результат тестов; connection strings/env dump не печатаются. Для native разрешён только явно переданный ниже test-only path, не унаследованный произвольный PYTHONPATH.

```powershell
New-Item -ItemType Directory -Force build | Out-Null
@'
import faulthandler
import os
import subprocess
import sys
from pathlib import Path

name, seconds, *args = sys.argv[1:]
out = Path('data/processed/w17-day2')
out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ)
for key in list(env):
    if key.startswith(('DATABASE_', 'ALEMBIC_', 'POSTGRES_', 'PG', 'RISK_', 'MODEL_', 'ROUTING_', 'SCENARIO_', 'GEOCODING_')) or key in ('APP_ENV', 'PYTHONPATH', 'PYTEST_ADDOPTS', 'PYTEST_PLUGINS'):
        env.pop(key, None)
env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
env['PYTHONIOENCODING'] = 'utf-8'
if env.get('W17_NATIVE_MODULE_DIR'):
    env['PYTHONPATH'] = str(Path(env['W17_NATIVE_MODULE_DIR']).resolve())
code = '''
import faulthandler,sys
faulthandler.enable()
faulthandler.dump_traceback_later(30, repeat=True)
from backend.app import settings
settings._DOTENV.clear()
import pytest
raise SystemExit(pytest.main(sys.argv[1:]))
'''
with (out / (name + '.log')).open('w', encoding='utf-8') as log:
    proc = subprocess.Popen([sys.executable, '-u', '-c', code, *args], env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        result = proc.wait(timeout=int(seconds))
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
        result = 124
print(name, 'exit=', result, 'log=', out / (name + '.log'))
raise SystemExit(result)
'@ | Set-Content -LiteralPath build/w17-day2-check.py -Encoding utf8
```

Каждую следующую команду запускать отдельно; после nonzero остановить соответствующую группу и сохранить log. Independent группы можно продолжать с отдельным outcome. Windows sandbox может блокировать создание socketpair ещё до HTTP; при повторении известного stack запускать тот же bounded тест в разрешённой среде с loopback, без изменения regression/runtime и без личной DB. `faulthandler` сам процесс не останавливает.

### 12.2 Baseline, offline и API/contract

```powershell
# Существующие tests; это новый результат только после фактического запуска на runtime SHA Д2
uv run --frozen --no-sync python build/w17-day2-check.py mvp-http 90 backend/tests/test_mvp.py::test_mvp_validates_context_and_never_falls_back -vv -s --tb=short
uv run --frozen --no-sync python build/w17-day2-check.py foundation 180 backend/tests/test_geocoding.py backend/tests/test_w17_draft_contracts.py backend/tests/test_contract_schemas.py backend/tests/test_routing_adapter.py backend/tests/test_week10_eu_risk_guard.py backend/tests/test_week12_houston_guard.py backend/tests/test_scenario_routing_guard.py backend/tests/test_migration_readiness.py etl/tests/test_manifest.py ml/tests/test_features.py -q -rs

# Предлагаемые новые файлы: запускать ПОСЛЕ реализации соответствующих blocks, не сейчас
uv run --frozen --no-sync python build/w17-day2-check.py geocoding-api 120 backend/tests/test_geocoding_api.py -q -rs
uv run --frozen --no-sync python build/w17-day2-check.py endpoint-api 120 backend/tests/test_route_endpoints.py backend/tests/test_scenarios_validation.py backend/tests/test_week12_risk_diagnostics.py -q -rs
uv run --frozen --no-sync python build/w17-day2-check.py capabilities-api 120 backend/tests/test_data_pack_capabilities.py -q -rs
uv run --frozen --no-sync python build/w17-day2-check.py http-regression 120 backend/tests/test_mvp.py backend/tests/test_api_errors.py backend/tests/test_app.py backend/tests/test_scenarios_validation.py -q -rs
uv run --frozen --no-sync python build/w17-day2-check.py eu-etl 180 etl/tests/test_eu_turn_endpoints.py etl/tests/test_eu_ambiguous_turns.py etl/tests/test_eu_road_graph.py etl/tests/test_road_graph_provider.py -q -rs
```

`test_week12_risk_diagnostics.py` без binary может пропускать native cases: добавить fake-boundary tests новой validation в этом файле либо test_route_endpoints, чтобы отсутствие native не скрыло HTTP bypass regression. Везде проверить actual counts/skips.

При реализации **после согласованных models/contract examples**, из той же чистой среды:

```powershell
uv run --frozen --no-sync python -m scripts.export_openapi
git diff -- contracts/openapi-v1.json
uv run --frozen --no-sync python build/w17-day2-check.py openapi 120 backend/tests/test_openapi_snapshot.py backend/tests/test_contract_schemas.py -q -rs
git diff --check
```

Экспорт не исполнять при подготовке данного плана. Не считать draft-data tests валидацией новых models: при реализации обновить/добавить checks accepted fixtures против действующей schema. Старые Scenario integer IDs и route result shape не должны измениться случайно.

### 12.3 Настоящий native smoke и готовность сборки

В Д1 нового importable binary не было. Compiler/CMake/Catch2 download/native build с нуля — явный prerequisite/резерв, а не часть 15 минут smoke. Подготовка на отдельном build path по [native README](../../cpp-router/README.md):

```powershell
$taskPython = uv run --frozen --no-sync python -c 'import sys; print(sys.executable)'
$taskPybind = uv run --frozen --no-sync python -m pybind11 --cmakedir
cmake -S cpp-router -B build/w17-day2-router -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON "-DPython3_EXECUTABLE=$taskPython" "-Dpybind11_DIR=$taskPybind"
cmake --build build/w17-day2-router --config Release --parallel
ctest --test-dir build/w17-day2-router -C Release --output-on-failure
```

Использовать доступный C++20 generator; на Windows default CMake может выбрать Visual Studio, `.pyd` тогда в Release. Отсутствие compiler/generator — setup blocker, не silent fake binding. CTest должен реально собрать/выполнить ненулевое число tests.

```powershell
$taskNativeDir = Join-Path (Get-Location) 'build/w17-day2-router'
if (Test-Path (Join-Path $taskNativeDir 'Release')) { $taskNativeDir = Join-Path $taskNativeDir 'Release' }
$env:W17_NATIVE_MODULE_DIR = $taskNativeDir
$env:PYTHONPATH = $taskNativeDir
uv run --frozen --no-sync python -c "import freight_router_py as n,hashlib,pathlib; p=pathlib.Path(n.__file__); print(p); print(hashlib.sha256(p.read_bytes()).hexdigest()); assert all(callable(getattr(n.RouterGraph,k,None)) for k in ['shortest_path_to_any','scenario_path','compare_diagnostics'])"
uv run --frozen --no-sync python cpp-router/tests/pybind_import_check.py
uv run --frozen --no-sync python build/w17-day2-check.py native 180 backend/tests/test_native_routing_e2e.py backend/tests/test_scenarios_native.py backend/tests/test_scenario_overlay_boundary.py etl/tests/test_eu_turn_endpoints.py -q -rs
uv run --frozen --no-sync python build/w17-day2-check.py full-eu 180 backend/tests/test_week10_eu_routing.py::test_full_eu_release_six_routes_versions_and_risk_guard -q -rs
```

Full EU test сам materialize-ит закреплённый archive в tmp_path и проверяет шесть направлений/все endpoint пары; не направлять output в личный существующий graph. При новой policy tests должны явно получить accepted policy либо маркированную fixture policy: не разрешать unlimited default ради старого pass. Fixture-policy native pass доказывает C++ boundary/controls, но не принятие production threshold.

Для standalone API полного EU дополнительно: `uv run --frozen --no-sync python -m scripts.materialize_eu_graph --output data/processed/w17-day2/eu-routing-v2`, затем явный process `ROUTING_EU_GRAPH_MANIFEST` на полученный manifest и `ROUTING_GEOMETRY_SOURCE=file`. Не экспортировать эти env глобально; очистить после отдельной smoke-сессии. Для standalone HTTP выбрать свободный loopback port и recorded PID, не обращаться к случайному процессу на 8000. Личную DATABASE_URL не наследовать.

### 12.4 Manual live и граница DB evidence

После получения реальных открытых пар и policy: включить Photon только в выделенной API сессии, записать base origin, source manifest/graph/network/policy identities. Выполнить GET для A/Б, **явно** выбрать returned candidates, отправить их coordinates в resolve и затем текущий routes/compare с coordinates/accepted identity preconditions. Проверить returned graph, реальные edge IDs/distance/geometry, snap distances и C++ module identity. Список candidates сам по себе не pass.

Максимум четыре upstream attempts на одну пару Houston и одну EU, если обе среды готовы; не повторять автоматически и не делать bulk search. На 429/timeout остановить live часть и записать provider/network blocker. Две пары каждой территории нужны от №1 для test coverage/threshold decision, но весь набор не обязан многократно ходить в public API. Неизвестные/неоднозначные адреса покрываются offline fixtures. Приватные адреса не писать в logs/evidence.

DB/native persistence E2E требует нового disposable project/DB с explicit URL и свободными портами; обычный unit runner намеренно удаляет DB env и для этого не подходит. Использовать W14/W16 documented harness и отдельный report в Д4 либо явно выделенном резерве. Существующие личные DB/.env/volumes не менять. Files-only freeze check не доказывает live DB readiness.

## 13. Передача команде и разделение ответственности

| Владелец | Нужный вход / результат | Срок и влияние |
|---|---|---|
| №1 | Coverage/bbox meaning, две проверочные адресные пары Houston и две EU, coordinates/source/attribution, boundary и inside-bbox-far cases | К старту Д2/не позднее T+135; без них thresholds и real flow blocked |
| №1 + №3 | Измеренные snap distances и предложение max per pack, учебные labels demo | Перед активацией policy; control distance не даёт approval автоматически |
| №2 + №3 | JSON/error semantics, EU target set/старый route boundary, identity preconditions, strict numeric acceptance | T+20 decision log; до ответа fixtures и независимая основа, не второй incompatible API |
| №3 | Async handlers/policy/capabilities/tests, current API origin, request/error headers, report | Fixtures доступны сразу; рабочий backend по мере готовности блоков, не только в конце дня |
| №2 | Candidate selection/invalidation/swap/AbortController/generation, live API consumer и form | №3 передаёт URL/fixtures заранее; UI изменения не входит в самостоятельную работу №3 |
| №1 + №2 | Общая карта, marker/snapped point/connector distinction, actual route geometry | Требуются для совместного visual flow; CLI backend pass их не заменяет |

**Самостоятельно №3:** code/contract lookup, provider lifecycle, normalization/errors/cache/limiter, query/coordinate validation, policy engine и 3 boundaries на fixtures, capability observations, API tests и standalone native smoke при наличии tools.

**На fixtures до входов команды:** ambiguity/empty/provider errors, boundary distances, graph races, all-state EU resolution, partial readiness, no-native/no-save counters. Такие tests не являются проверенными реальными адресами/coverage.

**Требуют данных/решений:** реальные пары/thresholds, disputed shape/headers/legacy numeric boundary. **Требуют совместной проверки:** UI candidate invalidation/stale results, marker positions/route rendering, отсутствие unsafe address flow и ограничений на карте.

### Готовые тексты — подготовлены, самостоятельно не отправлять

**№1, до начала реализации:**

> Нужны подтверждённые routing coverage, по две открытые адресные пары Houston/EU с coordinates и источниками, boundary/inside-bbox-far cases и measurements для thresholds. В Houston доступен только downtown extract; EU Duisburg control требует 508.337 m, общий 500 m ломает контроль. Подтверди также demo labels и отдельную demo policy. До ответа thresholds остаются inactive/draft, real flow не объявляю принятым.

**№2, пакет для UI уже сейчас:**

> Исходные drafts и 19 JSON доступны в contracts/drafts; Д2 подключает GET /api/v1/geocoding/search, POST /api/v1/route-endpoints/resolve и GET /api/v1/data-packs/{id}/capabilities. Пока это планируемые URL. Explicit local API origin сохраняется, same-origin /api/v1 — Д3. Candidate ID не router ID; API {lat,lon}, GeoJSON [lon,lat]. EU resolve возвращает neutral origin и весь target set; в текущий compare передавай исходные coordinates, не destination_node_ids и не первый target. Нужны решения по 422 resolution, ready naming, optional identity headers, старому integer network ID и strict numeric validation. На изменении текста/pack очищай selected candidate/resolve; swap требует нового directed calculation. 429/503 не означают empty; valid coordinates не уничтожай из-за сбоя нового поиска.

**№2/№1 после backend candidate:**

> Приложить точный runtime SHA/branch, actual API origin и accepted policy values/versions, JSON success/error, request/result headers и результаты offline/HTTP/native/live отдельно. Указать pending data/review/CI и недоступные территории. Проверьте две адресные точки → candidate selection → resolve → фактический route на карте, coordinate/mixed повтор и прямой POST отказ вне сети. Наличие backend fixtures не является совместным pass. Proxy/relative consumer integration остаётся Д3.

## 14. Риски, переносы и критерии остановки

| Риск | Timebox / признак | Действие и честный статус |
|---|---|---|
| Нет согласований №1/№2 | T+20 и T+135 | Дальше независимые fixtures/implementation candidate; policy не активировать; внешний blocker и новый срок vertical slice, без «молчание=approval» |
| Native environment отсутствует | К T+380 нет importable binary | 15 минут не превращать в многочасовой build; setup в явный резерв/Д4, native gate открыт |
| Photon отказ/429 | Один bounded live attempt на допустимый запрос | Остановить live, сохранить статус; не public Nominatim fallback и не infinite retry |
| HTTP hangs в sandbox | До 90 s на regression, stack socketpair | Повтор того же bounded теста в разрешённой loopback environment; no dependency downgrade/test deletion |
| Capability readiness не доказана | Нет безопасного bounded metadata predicate | Возвращать unknown/reason, не тяжёлый inference или dummy write; доделать observer в выделенный резерв |
| 7 ч недостаточно для boundary+readiness | T+240/T+300 milestones не выполнены | Сохранить приоритет search → общая endpoint защита → честные capabilities → errors/tests; недоделки и budget impact явные. Не выпускать live coordinate path без защиты diagnostics |
| Cross-worker public quota | Больше одного worker/replica | Не обещать process limiter global; deployment в таком режиме требует отдельного решения, не Redis migration внутри Д2 |
| Freeze mismatch | Backend уже после Д1; Router изменится от schemas/routing/diagnostics/OpenAPI | Сохранить W16 snapshots, отметить expected drift, не отключать gates/не capture ради зелёного check; reconciliation Д4/Д5 |
| Push/ff конфликт | Remote продвинулся/нет ancestry | Сохранить commit, исследовать refs; no reset/force. Если push blocked, отдельно указать локальный SHA и что не опубликовано |

На **Д3**: nginx/same-origin и health paths, frontend base helper/build consumers, proxy headers/Origin/privacy и дополнительные scenario integration checks. Базовую одинаковую validation трёх route входов не откладывать на Д3: иначе Д2 endpoint легко обходится.

На **Д4/Д5**: полноценный disposable DB/native/model E2E, startup/repeat/persistence/restore, second-person run и новый согласованный inventory baseline. Если Д2 не сделал ограниченный native/live smoke, это явный carryover с влиянием на приёмку, не скрытое уже выполненное условие.

Не входят без нового основания: полный nginx proxy в Д2, frontend redesign, новые модели/снятие ML guards, расширение дорожного графа, permanent geocoding DB table, production auth, physical EU road-closure expansion и release/tag.

## 15. Чеклист приёмки будущего Д2

- [ ] Реализационная ветка наследует опубликованный plan commit и все исправления Д1; записаны parent/runtime SHA и versions.
- [ ] Decision log разделяет accepted/proposed/pending/blocker; coverage/address pairs/thresholds действительно подтверждены либо соответствующий gate остаётся открытым.
- [ ] Три new APIs реализованы по одному принятому контракту, JSON/OpenAPI согласованы; старые shapes не изменены случайно.
- [ ] Search valid/ambiguous/empty/error cases работают через HTTP, ≤5 results, provider/attribution и synthetic корректны.
- [ ] Server-only URL и coverage context; no HTTP при import/create_app/capabilities; lifespan shutdown проверен.
- [ ] Отсутствие native/DB не скрывает независимый search; неизвестный pack не использует fallback.
- [ ] Общая policy учитывает graph/network/snap-policy identity и реальный max distance, проверена на bbox boundary/inside-far/nonfinite/strict numeric.
- [ ] Baseline/scenario/diagnostics одинаково защищены, direct coordinate POST не обходит resolve; invalid endpoints дают 0 inference/native/save calls.
- [ ] ID-only/mixed/zero/unreachable и scenario result headers сохранены; saved GET не пересчитывается по новой policy.
- [ ] EU neutral origin/полный arrival set/large signed IDs сохранены, контролям не навязан случайный 500 m limit.
- [ ] Capabilities отражает partial readiness, unknown там, где нет доказательства; GET без public search/inference/import/dummy writes.
- [ ] 429/503/validation errors имеют ApiErrorEnvelope, X-Request-ID и нужные retry/result headers; raw addresses не в обычных logs.
- [ ] TTL/LRU/single-flight/limiter работают на одном app service, cross-pack/lang/version isolation и cancellation проверены через HTTP.
- [ ] Offline/API/contract counts, skips и timeouts записаны на точном runtime SHA; public provider не вызывается automated suite.
- [ ] Настоящий native smoke и limited live address→resolve→C++ route реально выполнены либо честно blocked; fixture tests их не заменяют.
- [ ] MVP/Houston/EU ML guards сохранены; личные DB/.env/volumes не использовались и не изменены.
- [ ] №2 получил handoff и совместный UI/map flow подтверждён участниками либо pending явно отмечен.
- [ ] Runtime scope/freeze impact и carryovers оформлены без переписывания исторических W16 evidence.
- [ ] Commit/push дневной ветки и ff integration выполнены; общий PR остаётся Draft, CI не объявлен green без runs.

## 16. Публикация этого документа и первые действия Д2

В этом этапе меняется **только** `docs/planning/week-17-participant-3-day-2-plan.md`. Перед commit проверить все local links и JSON blocks, syntax Python runner snippet, Markdown tables, отсутствие secrets и `git diff --check`. В staged diff допускается ровно этот документ. Установка runtime, export OpenAPI, capture inventories, migrations и public address lookup для оформления плана не нужны.

Проверка подготовленного документа: **85 локальных ссылок** существуют, **14 встроенных JSON** разбираются и совпадают с исходными draft fixtures; все **19 source JSON** разбираются; Python interface/runner и вложенный child code проходят AST parse; Markdown tables имеют согласованное число колонок; бюджет равен 420 минутам. Runtime bytes относительно исходного SHA не менялись. Commit/push/remote ancestry проверяются отдельным завершающим шагом, их результат сообщается после фактической публикации.

После Conventional Commit (`docs(w17): plan participant 3 day 2`) выполнить обычный push новой ветки с upstream origin, сверить remote HEAD через ls-remote/connector и ancestry к `78d48b1`. Затем разрешённый существующим workflow fast-forward постоянной `codex/week17-participant3`, обычный push; PR #68 автоматически получает plan commit, остаётся Draft. Commit SHA этого документа определяется его Git revision и сообщается после публикации, не подставляется выдуманный SHA в текст.

Первые действия при начале реализации:

1. Fetch refs, проверить clean status/ancestry и создать implementation branch **от опубликованной вершины этого плана**, а не от main/старого Д1 SHA.
2. В T+0…20 проверить ответы №1/№2 и decision log; согласовать thresholds/coverage/identity interface либо зафиксировать blockers без активации политики.
3. Поднять clean locked unit/API среду и проверить инструменты/native prerequisites. Подключать существующий async service через lifespan; продолжать search DTO/handler, затем общую policy во всех трёх входах.

Сообщения участникам, новый PR/MR, review request и merge в main при подготовке этого документа не выполняются. Реализация Д2 не начата.
