# W17 · Участник №3 · План Дня 1

Дата исследования: **23 ноября 2026**, Europe/Moscow. Владелец: №3 — Python Backend, ML, геокодирование и интеграция запуска.

**Статус: план для выполнения и согласования.** В рамках подготовки изменён только этот документ. Новые endpoints, adapter, proxy, миграции и изменения runtime здесь не реализованы. Примеры ниже — проекты, не действующий API и не подтверждение согласования с №1/№2. Все оценки времени относятся к будущему выполнению Д1.

**Выполнение Д1, 23.11.2026:** основа adapter, offline tests и отдельный draft пакет реализованы в следующей ветке цепочки. Фактические проверки, SHA, ограничения приёмки и передачи приведены в [отчёте Дня 1](week-17-participant3-day1-report.md). Исходные исследовательские сведения ниже сохранены как история подготовки, а не текущие CI/runtime статусы.

## 1. Цель и измеримый результат

За **360 минут** подготовить проверяемую исходную точку, три проекта API contracts с примерами и ошибками, тестируемую основу backend adapter для Photon и пакет интерфейсов для frontend/proxy. Разбивка строго соответствует [недельному плану](week-17-unified-product-plan.md): **60 + 120 + 120 + 60 минут**.

К концу будущего Д1 должны существовать:

1. Протокол baseline с SHA, версиями locked environment, фактическим результатом HTTP-теста и отдельными статусами unit/native/DB/CI. Timeout и skipped указаны явно; исключение HTTP-теста не превращает API в «проверенный».
2. Reviewable draft capabilities/search/resolve: JSON, словарь полей, HTTP statuses, причины недоступности, EU target set, решения и открытые вопросы. №2 получает материалы **к T+180 минут**, до завершения adapter.
3. Основа adapter: интерфейс provider/transport, нормализация fixtures, typed failures, server settings и управляемые часы/cache/limiter. Действующие API handlers и полная endpoint policy — Д2.
4. Согласуемая спецификация `/api/v1` через frontend origin, перечень nginx/Compose/build/consumer правок и готовые тексты передачи. Сам proxy — Д3 по недельному плану, не Д1.

Работа считается полностью принятой за Д1, когда проверки выполнены, а решения №1/№2 подтверждены явно. Если ответа нет, результат №3 обозначается «draft передан, согласование ожидается», с конкретным блокером; молчание не является принятием. Общий shell и карта — результаты других участников, не условие создания adapter fixtures.

## 2. Git, исходная точка и цепочка веток

| Поле | Факт на момент подготовки |
|---|---|
| Репозиторий | `C:/Users/names/Downloads/SIOMA/Projects/freight-disruption-radar` |
| Начальная ветка | `main` |
| Начальный HEAD и обновлённый `origin/main` | **`63d666eea08aade32011625c3a0af88de64f2a2e`** |
| Созданная новая ветка | **`codex/week17-participant3-day1-plan`** |
| Постоянная ветка общего draft PR | **`codex/week17-participant3`**, создана позднее по отдельному запросу пользователя из plan commit `6e143598747fd8e98f8c3cbcdcc0f164fe8d86d0` |
| Основание ветки | Обновлённый `origin/main`, тот же полный SHA; имя было свободно |
| Начальное дерево | `git status --porcelain=v1` пуст; чужих tracked/untracked изменений не обнаружено, отдельный worktree не потребовался |
| Инструкции | Применимых `AGENTS.md` в родительских каталогах и репозитории не найдено; прочитаны README, CONTRIBUTING, CODEOWNERS, PR template |
| Обновление remote | SSH fetch: `Permission denied (publickey)`; HTTPS fetch `main:refs/remotes/origin/main` выполнен успешно, без изменения URL origin |
| Независимая сверка | GitHub connector: `branches/main` возвращает тот же полный SHA |
| Граница | Наличие игнорируемых локальных `.env`, build и volumes не означает разрешения использовать их для тестов; они не изменяются |

Актуальное указание пользователя о новой ветке имеет приоритет над разделом «Работа в main» недельного плана. Название `codex/...` также задано пользователем и имеет приоритет над перечнем префиксов CONTRIBUTING. Squash только при **одном итоговом PR/MR**, не между последовательными ветками.

### Как сохранить «лестницу» для одного MR

```text
origin/main@63d666eea08aade32011625c3a0af88de64f2a2e
  └─ codex/week17-participant3-day1-plan          [опубликованный план]
      └─ codex/week17-participant3                [постоянный head общего draft PR]
          └─ codex/week17-participant3-day1-foundation [создать при начале выполнения Д1]
              └─ codex/week17-participant3-day2-geocoding-resolve
                  └─ codex/week17-participant3-day3-proxy-boundary
                      └─ codex/week17-participant3-day4-integration
                          └─ codex/week17-participant3-day5-acceptance
                              └─ codex/week17-participant3-reserve [только при необходимости]
```

Последующие дневные имена — предложенная схема для будущей работы. Не создавать заранее пустые ветки из `main`: это не обеспечит наследование ещё не существующих коммитов. Каждая новая ветка создаётся **после commit/push предыдущего этапа из его проверенного HEAD** и сохраняет все предыдущие коммиты. Постоянная ветка `codex/week17-participant3` продвигается к завершённым дневным вершинам через fast-forward, поэтому номер и head branch общего PR не меняются. Д6–Д7 — резерв, новые ветки нужны только при фактических изменениях. Созданы ветка плана и постоянная интеграционная ветка; будущая реализация не начата.

Перед каждым переходом: чистый `git status`, fetch, проверка local/remote имени (`git branch --list`, `git ls-remote --heads origin <name>`), `git log`, затем `git switch -c <next> <previous>` и обычный `git push -u origin <next>`. При занятом имени исследовать `git log --left-right <previous>...<existing>` и ancestry; не пересоздавать, не reset, выбрать свободный суффикс. Проверка цепочки: `git merge-base --is-ancestor <previous> <next>` должна вернуть 0. Нельзя заново начинать каждый день из `main` или cherry-pick предыдущий день в независимую ветку.

По отдельному последующему запросу пользователя общий PR создаётся уже сейчас **как draft**, из `codex/week17-participant3` в `main`. Он остаётся draft до полного выполнения всего плана, не переводится в ready for review и не получает запросов ревью до этого момента. Страница PR в браузере не открывается. Это указание заменяет прежнее намерение создать PR только в конце.

После завершения очередного этапа: проверить ancestry, переключиться на чистую `codex/week17-participant3`, выполнить `git merge --ff-only <completed-day-branch>` и обычный push этой постоянной ветки; PR обновится автоматически. При расхождении истории остановиться и исследовать commits, без reset/force. Следующую дневную ветку создавать из обновлённой интеграционной вершины либо идентичной завершённой дневной вершины. Финальный MR включает весь cumulative diff; отдельные MR по дням не создаются. Если нужен актуальный main, безопасно merge `origin/main` в текущую дневную вершину с повтором затронутых проверок, затем fast-forward постоянной ветки; не вносить конкурирующие runtime commits непосредственно в неё.

CONTRIBUTING требует Issue для существенной реализации: отдельного W17 Issue на момент проверки нет; подготовить его содержание в пакете передачи и завести при начале реализации/командной организации, не считать #65 задачей W17.

## 3. Реестр источников и их актуальность

Приоритет доказательств: прочитанный код/manifest и результат команды на указанном SHA → актуальный snapshot контракта → текущие руководства → исторические отчёты. Описание успешного запуска в документе не заменяет новый запуск.

| Источник | Какие решения определяет | Актуальность и результат сверки |
|---|---|---|
| [README](../../README.md), текущие разделы до исторического плана | Роли, Compose, ограничения, Node 24, отдельный EU bootstrap | Согласуется с Compose/build/risk. Старые недельные задания ниже исторические; W16 завершённость не равна release/CI acceptance |
| [CONTRIBUTING](../../CONTRIBUTING.md), [CODEOWNERS](../../.github/CODEOWNERS), [PR template](../../.github/PULL_REQUEST_TEMPLATE.md) | Conventional Commits, review, contract-first, запрет secrets/artifacts | Действуют; новая ветка и один итоговый MR согласно текущему запросу. Shared frontend foundation требует №1/№2 |
| [Единый план W17](week-17-unified-product-plan.md), разделы «Адреса», «№3», Д1, A01–A28 | Объём, распределение 6 ч, Photon, snap policy, handoff, последующие дни | Прочитан полностью. Ссылается на предшествующий `220b747...`; текущий `63d666e...` добавляет сам план. Работа в main переопределена пользователем |
| [OpenAPI guide](../api/openapi.md), [contracts README](../../contracts/README.md), [OpenAPI JSON](../../contracts/openapi-v1.json) | Формальный текущий REST, ошибки, источник схем Pydantic | Snapshot содержит существующие routes/scenarios/MVP, **не содержит** трёх новых endpoints. Д1 draft остаётся в документации; экспорт только после согласования и реализации |
| [MVP v1](../../contracts/mvp-v1.md), [MVP schema](../../contracts/mvp-response-v1.json) | DB read-only context, `routing_data_pack=null`, provenance guard | Подтверждено `mvp.py` и регрессионным тестом; упоминание optional pack в начале текста уточняется обязательным null ниже |
| [Scenario API](../../contracts/scenario-v1.md) | Immutable records, 1–500 overrides, origin/write gates, результат в header | Проверено по `scenarios.py`/store. Read endpoints также проходят `_enabled`; чтение не считать доступным при отключённом API |
| [Scenario routing](../../contracts/scenario-routing-v1.md), [RouteResult v2](../../contracts/route-result-v2.md) | Native overlay, target sets, приоритет manual/model/base, ID, zero route | Действующие вычислительные инварианты. Ни геокодер, ни Python не вычисляют путь |
| [Примеры](../../contracts/examples/): [route request](../../contracts/examples/route-request.json), [comparison](../../contracts/examples/route-comparison.json), [presets](../../contracts/examples/route-presets.json), [scenario create](../../contracts/examples/scenario-create.json), [resolve edges](../../contracts/examples/scenario-resolve-edges.json), [scenario request](../../contracts/examples/scenario-route-request.json), [risk request](../../contracts/examples/risk-predict-request.json), [error](../../contracts/examples/api-error.json), [catalog](../../contracts/examples/data-packs.json) | Совместимость request/response, fixture входы | Fixtures не гарантируют готовность runtime. Старый error example имеет `ROUTE_NOT_FOUND`, код сейчас выдаёт `not_found`; catalog fixture не содержит optional EU. Старые fixtures не копировать как наблюдаемое состояние |
| [Отчёт №3 W16](week-16-participant3-report.md) | История unit/E2E/reproduction/startup/restore и ограничений | Исторические SHA и числа, не текущий pass. Внутри есть старые draft/pending/live-demo абзацы, переопределённые верхним status |
| [Backend freeze policy](../release/backend-freeze.md), [inventory](../release/backend-freeze.json) | Scoped bytes и проверка воспроизводимости | Прочитаны metadata и перечень файлов; **164 файла**, source `14a2433001f466bbcc37702be561cd29d28bf2d0`, pending пуст. Проверка целостности прошла при подготовке |
| [Router freeze policy](../routing/router-freeze.md), [inventory](../routing/router-freeze.json) | Native/boundary/locks/Compose inputs | **86 файлов**, тот же source, pending #66 сохранён исторически; integrity прошла. GitHub уже merged #66: inventory declaration устарела, `--require-integrated` не выдавать за зелёный |
| [W16 checklist](../release/week16-checklist.md) | Gates release, clean/repeat/restore, second person | Незаполненные старые checkbox не подтверждают текущий PR state. Merge #63/#64/#66 проверен отдельно; ни тег, ни новый релиз не входят в Д1 |
| [DB freeze](../../database/docs/week-16-freeze.md), [DB inventory](../../database/audits/week-16/freeze.json) | Alembic `202611160001`, SQL/catalog, 29 relations/14 functions | Files-only check прошёл: 15 файлов, `database_checked=false`; это не проверка живой схемы, ACL или личной БД |
| [Bootstrap checklist](../bootstrap-checklist.md) | Историческая минимальная готовность клона | Отмеченный bootstrap CI green — прошлое свидетельство, не актуальный CI SHA |
| [Demo sources](../etl/demo-sources.md), [archive manifest](../../contracts/data-packs/eu-nl-de-be-2024/demo-archive.json) | Закреплённый ZIP, provenance, идемпотентность EU | Согласуется со scripts/bootstrap_demo.py; ordinary Compose не импортирует EU analytics. Не скачивать новые upstream bytes вместо pinned release |
| [Scenario rehearsal](../routing/scenario-rehearsal.md), [native README](../../cpp-router/README.md) | Режимы запуска, настоящая БД/native, поведение URL, build | Текущий URL может пересчитать result; W17 требует изменить UX reload отдельно с №2. Static preview не считается E2E |
| [Shared Data API](../shared-data-api.md) | Старый Yandex/Supabase loop и admin upload | **Исторический deployment guide**, не source of truth локального W17. Его cloud URL действительно остался default в build, но доступность/права/версия deployment не проверялись; записи туда не выполнялись |
| [dev-mini manifest](../../data/sample/dev-mini/manifest.yaml), [controls](../../data/sample/dev-mini/expected-routes.json), [nodes](../../data/sample/dev-mini/road_nodes.csv) | Учебный граф, каталог объектов, контроль 1→6 | 6 узлов/12 directed edges; география и ML synthetic. Числа controls не равны живому inference |
| [Houston manifest](../../data/sample/osm-houston-downtown/manifest.yaml), [control](../../data/sample/osm-houston-downtown/expected-route.json) | Малый extract, release, node IDs/1082.754 m | Bbox lat 29.748…29.758 / lon −95.377…−95.365. Реальные адресные пары ещё нужны от №1; control по ID не доказывает поиск адреса |
| [EU routing guide](../../data/packs/eu-nl-de-be-2024/routing/README.md), [release](../../data/packs/eu-nl-de-be-2024/routing/release.json), [source](../../data/packs/eu-nl-de-be-2024/routing/source.json), [controls](../../data/packs/eu-nl-de-be-2024/routing/control-routes.json) | Полный v2 graph, 6 направленных controls, snap distances | 148844/162787, release 2026110803. Не смешивать с маленьким [offline manifest](../../data/sample/eu-osm-offline/manifest.yaml): release 2026110804, 25 states/23 edges |
| [EU analytics manifest](../../data/packs/eu-nl-de-be-2024/manifest.yaml), [API manifests](../../contracts/data-packs/eu-nl-de-be-2024/manifest.yaml) | Eurostat scope и pinned source identity | Имя pack общее, но это **не routing manifest**. 44000 т BE-reported NL→DE не относятся автоматически к дороге |
| [pyproject](../../pyproject.toml), [lock](../../uv.lock), [workflows](../../.github/workflows/) | Воспроизводимость и матрица проверок | Python 3.11–3.13, Node 24; CI смешивает locked W16 и pip-based старые jobs, поэтому «весь CI locked» неверно |

### Удалённые факты, проверенные 23.11.2026

Через подключённый GitHub выполнены read-only запросы к `GOGSIM/freight-disruption-radar`:

- Поиск всех открытых PR: пусто. [#63](https://github.com/GOGSIM/freight-disruption-radar/pull/63), [#64](https://github.com/GOGSIM/freight-disruption-radar/pull/64), [#66](https://github.com/GOGSIM/freight-disruption-radar/pull/66) — `closed`, `merged=true`, merged 22.11.2026. Это статус интеграции, не подтверждение review всех W17 изменений.
- Открытые Issues: [#65 W16 Backend/ML](https://github.com/GOGSIM/freight-disruption-radar/issues/65), [#46 W12 ML/scenarios](https://github.com/GOGSIM/freight-disruption-radar/issues/46), [#20 W7 OD/exposure](https://github.com/GOGSIM/freight-disruption-radar/issues/20). Их открытость не означает отсутствие соответствующего кода; отдельных W17 Issues поиск не вернул.
- [Check runs исходного SHA](https://api.github.com/repos/GOGSIM/freight-disruption-radar/commits/63d666eea08aade32011625c3a0af88de64f2a2e/check-runs): `total_count=0`. Combined status — `pending`, `statuses=[]`, `total_count=0`: это отсутствие statuses, а не реально выполняющийся job.
- [Последние runs](https://api.github.com/repos/GOGSIM/freight-disruption-radar/actions/runs?per_page=8): последние 8 из 327 — `completed/cancelled`, 22.11.2026, другие SHAs (`35977d4...`, `1ea0bb1...`). Пример: [45040391997](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/45040391997).
- Connector отклонил workflow-list и workflow-definition endpoints (`INVALID_ARGUMENT`, URL allowlist). Поэтому текущий флаг `disabled/active` workflow не установлен. Верх W16 report сообщает об отключении исторически; доступные runs подтверждают отмены, но **не доказывают**, что Actions до сих пор выключены. В Д1 повторить через доступный GitHub UI/CLI/API; не менять billing/runners/settings.

### Что проверено командами при подготовке, а что ещё нет

Выполнены Git status/ref/fetch, чтение кода и JSON, а также три read-only integrity checks:

| Проверка | Результат на исходных runtime bytes |
|---|---|
| `python -m scripts.verify_backend_freeze --check docs/release/backend-freeze.json` | OK, 164 файла; fingerprint `d0d99d317af6eae4199c4a3b8e972a32320ef1f9ac1172410f174ba79011d6e0`, pending=0 |
| `python -m scripts.verify_router_freeze --check docs/routing/router-freeze.json` | OK, 86 файлов; fingerprint `a7e288e4e630860c3de19b4c21e8719db9f14ddef97a00c43e2372281178823c`, pending=1 |
| `python -m scripts.verify_week16_db --files-only` | `status=ok`, revision `202611160001`, 15 файлов, `database_checked=false` |

Новая locked установка, HTTP/unit suite, compiled native, Docker, live DB, ML reproduction, адресный public lookup и frontend runtime **при подготовке не запускались**. Их будущий порядок ниже. Нельзя перенести исторические `339 passed` или `26 passed, 1 deselected` в новый baseline как результат этого SHA.

## 4. Карта кода: существующее поведение и точки будущего изменения

Ссылки на строки относятся к исходному SHA; после реализации номера нужно обновить.

| Участок | Проверенное поведение | Планируемое применение |
|---|---|---|
| [main.py:50](../../backend/app/main.py#L50), [readiness:182](../../backend/app/main.py#L182) | `create_app` создаёт registry/risk service; ready = DB + native + наличие bundle + класс postgres repository | Не использовать один `ok` для всех capability. Добавить adapter wiring в будущую реализацию, отдельно проверить middleware/lifecycle при диагностике HTTP |
| [db.py:283](../../backend/app/db.py#L283) | Alembic head, tables, road seed, PostGIS; не проверяет наличие конкретных EU releases/модели/scenario write permissions | DB health — dependency, не доказательство аналитики и успешной записи |
| [router.py:125](../../backend/app/api/v1/router.py#L125), [data_packs.py:28](../../etl/data_packs.py#L28) | `ready` сравнивает manifest/snapshot identity; `entry.graph` и методы native не проверяются. Legacy DB catalog может быть дополнен файловыми manifests | Additive capabilities отдельно, старый catalog shape сохранить |
| [routing.py:66](../../backend/app/routing.py#L66), [check_native_ready:95](../../backend/app/routing.py#L95) | Registry предзагружает графы, отсутствие binding допускает graph=None; native ready делает same-node check и проверяет 4 старых метода | Для capability сценариев дополнительно нужен callable `scenario_path`; EU — `*_to_any`. Same-node check не доказывает правильность всех controls |
| [routing.py:170](../../backend/app/routing.py#L170), [router.py:203](../../backend/app/api/v1/router.py#L203) | Baseline и scenario dispatch разделены; EU risk explicitly 503. Shortest/safest остаются в C++ | Д2 общий endpoint validator перед любым native call, Д3 полнота orchestration и diagnostics |
| [schemas.py:285](../../backend/app/schemas.py#L285), [request:301](../../backend/app/schemas.py#L301) | Для каждой стороны ровно node ID или Coordinate. ID — canonical signed int64 string. Адресов и ожидаемой graph identity в route request сейчас нет | Search отдельно; результат resolve не менять самовольно в новый RouteCompareRequest. Координаты повторно валидировать на route/scenario boundary |
| [routing.py:301](../../backend/app/routing.py#L301), [resolve:325](../../backend/app/routing.py#L325) | Haversine min с deterministic tie; нет bbox/max snap distance. Node ID проверяется по принадлежности snapshot | Общая policy обязана сохранить текущий выбор ближайшего endpoint, добавить отказы, а не искать дальше «до связного маршрута» |
| [road_graph.py:66](../../etl/providers/road_graph.py#L66), [EU config](../../etl/eu_routing.py#L15) | Физические EU endpoints группируются по `osm_node_id`; один neutral start, `arrival_node_ids` — sorted **все** states группы, включая neutral start. Хеши/identity проверяет configured_manifest | Не фильтровать neutral start из target set: он нужен и для корректного same-point zero route. Не путать physical ID и derived router IDs |
| [scenarios.py:93](../../backend/app/scenarios.py#L93), [run:293](../../backend/app/scenarios.py#L293) | `_enabled` проверяет process env APP_ENV, write flag, configured DB, allowlist Origin; вызывается и для GET. При расчёте проверяются graph/network/edges; координаты проходят те же private resolvers | Policy вызывается в baseline и scenario; X-Scenario-Result-ID и persisted unreachable сохранить. Не создавать результат при невалидных endpoints |
| [mvp.py:19](../../backend/app/mvp.py#L19), [endpoint:183](../../backend/app/mvp.py#L183) | `MvpContext.routing_data_pack: None`, endpoint принудительно ставит null; helper `routing_pack` существует, но не используется для включения ML | Сохранять guard: совпадение graph/hazard key/impact version не доказывает release события и calculation после reimport |
| [risk.py:16](../../backend/app/risk.py#L16), [service](../../ml/inference/service.py) | Trusted artifact + repository; Houston admission требует matching held-out hash, calibration, prediction store и `approved_data_packs`; baseline Houston модель не принята | Capabilities показывают фактический запрет, не обучают/одобряют модель. Наличие dev-mini bundle не включает ML Houston/EU |
| [international.py:111](../../backend/app/international.py#L111), [endpoint:191](../../backend/app/international.py#L191) | Snapshot проверяет pinned GISCO/Eurostat/GDACS releases, GT01/GT04/mapping/geometry. Missing/inconsistent →409, service/DB→503 | EU analytics readiness отдельно от дорожного registry. Избегать тяжёлого полного snapshot на каждый capability GET |
| [route_diagnostics.py:207](../../backend/app/route_diagnostics.py#L207), [controller:300](../../backend/app/route_diagnostics.py#L300) | Diagnostics controller отдельно вызывает `_resolve_node` / `_resolve_destination`, в сценарном режиме публикует result | Включить этот реальный третий call site в общий validator, иначе останется обход новой snap policy через diagnostics |
| [settings.py](../../backend/app/settings.py), [Compose](../../compose.yml) | settings читает `.env` при import; пустая env строка не перекрывает dotenv. Часть routing/scenario настроек читает только os.getenv | В чистых tests изолировать process env **и** `settings._DOTENV`; не править личный `.env`. Новый geocoder config должен иметь единый способ чтения |
| [Dockerfile.frontend](../../Dockerfile.frontend), [build.mjs:15](../../frontend/scripts/build.mjs#L15), [.env.example](../../.env.example) | nginx отдаёт static, custom proxy отсутствует; Compose build arg — absolute localhost API; без arg build использует старый cloud default | Д1 спецификация, Д3 nginx/config + tests. Изменение одного Compose arg на `/api/v1` недостаточно |
| [scenario-workspace.js:56](../../frontend/src/features/scenarios/scenario-workspace.js#L56) | Требует `http(s)://` и отклоняет `/api/v1`; workspace URL functions отдельно используют absolute page href | №2 получает обязательную задачу нормализации API base и consumer tests. Не ломать page permalink validation |
| [build config generation:592](../../frontend/scripts/build.mjs#L592) | apiUrl размножается в map/workspace/MVP/international/exposure/impacts/data-packs configs; `index.html` копирует MVP | №2 меняет общий config и все consumers; №3 предоставляет интерфейс, не самовольный shared frontend patch |

### Важные противоречия и допущения

1. **Документы W16 pending, GitHub merged:** #63/#64/#66 не являются открытыми dependencies. Router inventory всё ещё содержит pending #66; не удалять запись ради check. Исторические reports и измерения остаются неизменными, reconciliation — последующий согласованный W17 baseline.
2. **Каталог ready ≠ capability ready:** graph snapshot может быть загружен без native, модель без feature context, DB без EU releases, configured DB без права записи. Д1 описывает независимые признаки, `unknown` предпочтительнее ложного ready.
3. **Общий readiness строже shortest:** недоступная ML-модель делает `/health/ready` 503 даже если native shortest способен работать. Не менять этот health contract в Д1; capabilities описывает конкретную функцию. Compose всё ещё зависит от старого health gate.
4. **ID:** дорожные node/edge/physical IDs и новые network ID поля проектируем строками. Но существующий Scenario API уже имеет `network_release_id: integer`, клиент проверяет safe integer. Д1 не «исправляет» действующий контракт: для нового draft строка, на границе старого scenario API — явное безопасное преобразование либо сохранение его исходной identity, согласовать с №2. Нельзя приводить derived EU node IDs к JS Number.
5. **BBox:** Houston manifest — область extract, bounds узлов — другая сущность; EU bbox 49.9…52.0/4.3…8.9 включает много территории без дорог. Предварительный bbox check не гарантирует snap или directed connectivity.
6. **Thresholds ещё не приняты:** Houston 500 m из недельного плана — гипотеза; EU 1000 m ниже — fixture hypothesis, не production policy. EU control Duisburg уже требует 508.3374 m: общий лимит 500 m сломает контроль. `CONNECTOR_MAX_DISTANCE_M=25000` относится к другой задаче и resolver его не использует.
7. **Demo geography:** dev-mini longitudes −95.40…−95.34 не равны bbox реального Houston. Каталог — учебные названия настоящих synthetic nodes, без выдуманной связи с реальными домами.
8. **OpenAPI и freeze:** «новые endpoints запрещены» относится к W16 frozen candidate; W17 — новый цикл с review нового baseline, не разрешение переписать прошлые evidence. Документ плана вне scoped runtime.
9. **Public provider:** доступность Photon не доказана чтением README. Д1 fixtures не являются выполнением реального address flow; live smoke с открытыми адресами планируется отдельно и ограниченно.

## 5. Исполнимая последовательность: ровно 6 часов

Время T — от начала будущего выполнения. При отсутствии внешних данных продолжается независимая работа на явно помеченных fixtures. Ни один fixture не переводит readiness реальной среды в ready.

| Интервал / бюджет | Входные данные | Конкретные действия | Будущие файлы / результат | Зависимости | Проверки и критерий готовности |
|---|---|---|---|---|---|
| T+00…10, **10 мин**, baseline | Этот план, clean parent HEAD | Создать следующую ветку из актуальной `codex/week17-participant3`, включая исправления; записать SHA/OS/tools; проверить origin и отсутствие drift; запустить clean locked setup | `data/processed/w17-day1/` (ignored evidence); будущий `docs/planning/week-17-participant3-day1-report.md` | uv, Python 3.11, доступ к package registry | Установка без изменения lock, settings/env не из личной БД; failing setup имеет log и timebox |
| T+10…30, **20 мин**, baseline | Locked env, ранее зависший HTTP test | Диагностика по §8: 90 s process cap, stack dump через 30 s, один диагностический повтор при необходимости | Ignored stdout/stacks/JUnit; в report точный nodeid, exit/timeout | Нет зависимости от №1/№2, публичного Photon и DB | Тест реально прошёл либо зафиксирован воспроизводимый timeout/error с границей; HTTP validation не объявлена пройденной при зависании |
| T+30…50, **20 мин**, baseline | Installed extras, read-only inventories | Запустить короткий unit/contract/ETL/ML guard набор. Разделить fake adapter и реальный native smoke; полную сборку не втискивать за счёт contracts | Report: pass/fail/skip по группам; import path/hash native если доступен | Compiled module нужен только для native результата | Snapshot не экспортируется; fake binding подписан; отсутствие native фиксируется как gap, не pass |
| T+50…60, **10 мин**, baseline | Connector/CLI/UI и candidate SHA | Проверить PR/Issues/check-runs/runs/workflow state, записать IDs и checkout SHA; сформировать backlog блокеров | Report + draft W17 Issue текст | GitHub read access | No checks ≠ pending job ≠ green. При API allowlist — явная граница доступа. **Итого baseline 60 мин** |
| T+60…100, **40 мин**, contracts | Readiness map §4, manifests | Зафиксировать независимые capabilities, reason codes, coverage/policy identity; добавить три pack fixtures + missing native/DB/model/EU/import cases | Предлагаемые `contracts/drafts/w17-capabilities.md`, `contracts/drafts/examples/w17-capabilities-*.json` | №1 подтверждает analytics/coverage; до ответа draft | Матрица §6 не обещает ML EU/Houston, scenario write без gate или route из DB MVP |
| T+100…140, **40 мин**, contracts | JSON §6 и действующий RouteCompareRequest | Описать search params/candidates/errors и resolve/identity/distance/arrival sets; выписать backward compatibility и повторную валидацию обычных/scenario POST | Предлагаемые `contracts/drafts/w17-geocoding.md`, `w17-route-endpoints.md`, draft examples | №2 — EU boundary, №1 — реальные пары/threshold | Все поля и nullability определены; mixed endpoint input в существующем route API сохранён; native IDs строки |
| T+140…180, **40 мин**, contracts | Два draft пакета, ответы №1/№2 если поступили | Проверить JSON parse + shape и ошибки, подготовить review matrix; передать №2 fixtures/API states до adapter; запросить подтверждения через командный процесс | Drafts + report decision log: pending/accepted/rejected, владелец вопроса | Review №1/№2, не предполагать ответ | №2 может строить UI на fixtures без живого backend; нерешённые thresholds выделены. **Итого contracts 120 мин** |
| T+180…205, **25 мин**, adapter | Официальные Photon docs, §7 | Создать provider protocol, DTO, typed errors и injected transport/clock; server-only URL config, valid scheme/timeout/limits | Предлагаемые `backend/app/geocoding.py`, `backend/app/geocoding_providers/photon.py`, `backend/app/settings.py` | Д1 contract draft; точный HTTP client из lock без upgrade | Никакого HTTP при import/create_app; provider URL не из query; API handlers пока не обещаны |
| T+205…245, **40 мин**, adapter | Raw provider fixtures | Написать normalizer Point→lat/lon, labels/source/attribution/dedupe; DemoCatalogProvider по существующим node IDs | `backend/tests/fixtures/geocoding/`, normalizer, каталог dev-mini (предлагаемые новые файлы) | Учебные названия №1 может отредактировать позже | Fixtures с missing/invalid props, больших signed IDs, двух кандидатах, пустом ответе; нет guessed real address |
| T+245…275, **30 мин**, adapter | Fake transport/clock | Реализовать либо выделить минимальные проверяемые seams для total timeout, bounded TTL/LRU, single-flight, limiter и typed 429/unavailable; перечень оставшейся production wiring | Adapter foundation + `backend/tests/test_geocoding.py` | Без DB/Redis/new tables | Тесты на поведение §7 с fake clock; число upstream calls проверяется; failures не кэшируются как empty |
| T+275…300, **25 мин**, adapter | Foundation и test matrix | Прогнать offline tests; перечислить недоделки transport/wiring и параметров. При готовой основе максимум один manual public smoke по заранее проверенному открытому адресу, отдельно от suite | Test evidence, live result только если реально получен; pending части в report | Live smoke зависит от сети/политики и адреса №1 | Нет постоянных public calls, нет автопереключения на Nominatim. Skeleton считается готовым по fixtures, live path остаётся Д2. **Итого adapter 120 мин** |
| T+300…325, **25 мин**, config | Существующие build/Compose/consumers | Зафиксировать base URL contract, server env, path preservation, readiness/header semantics, ownership и список Д3 nginx changes | Draft config/handoff, без proxy runtime в Д1 | №2 build/API client, №1 map config | Проверка всех generated configs и absolute-only validator перечислена; обычные порты/volumes не меняются |
| T+325…345, **20 мин**, config | Drafts, thresholds inputs | Подготовить тексты §9, сверить №1/№2 ответы; разнести решения/блокеры; определить первые интеграционные проверки Д2 | Report + передаваемые тексты | Командное согласование | Что можно делать на fixtures указано; не записывать «согласовано» без участника/решения |
| T+345…360, **15 мин**, config | Diff/evidence | Проверить scope, links/JSON, budget, git diff; Conventional Commit и push дневной вершины; fast-forward постоянной ветки существующего draft PR, без создания нового MR | Reviewable Д1 commit + remote branch + report | Git push access | Evidence на точный SHA, секреты/processed/model не staged; неподтверждённые gates открыты. **Итого config/handoff 60 мин** |

**Проверка арифметики:** baseline 10+20+20+10=60; contracts 40+40+40=120; adapter 25+40+30+25=120; config 25+20+15=60; всего **360 минут**. Ожидание ответа, package download и HTTP diagnostics расходуют эти интервалы, не добавляют скрытые часы. При задержке применяется §10.

## 6. Проекты трёх контрактов для согласования

Ниже — достаточные fixtures для начала UI. Перед переносом в действующий `schemas.py` нужны решения №1/№2. Пока **не изменять** `contracts/openapi-v1.json`, `contracts/examples/` и freeze inventories: draft examples будущего Д1 размещать в отдельной draft зоне. Добавление draft под `contracts/` само попадёт в Backend freeze scope — заранее учитывать это как W17 drift, не перехешировать W16 ради зелёной проверки.

### 6.1 Общие правила

- JSON objects новых request/response моделей: `extra=forbid`; никаких необъявленных полей. В словаре «обяз.» означает присутствует, даже если допускает null; «опц.» — можно опустить с указанным default.
- Coordinate: object с обязательными **числовыми** `lat` и `lon`; конечные значения, lat ∈ [−90,90], lon ∈ [−180,180]. Новые модели отвергают bool, NaN/Infinity и numeric strings; усиление текущего Coordinate обсуждается как совместимость отдельно. GeoJSON/MapLibre — `[lon,lat]`.
- Новый network release ID — canonical decimal string, положительный signed int64; node/edge/physical IDs — canonical signed int64 strings, допускают 0 и отрицательные. Не UUID и не JS Number. Candidate ID — opaque namespaced string, **не router node ID**.
- Все ошибки используют действующий `ApiErrorEnvelope`: `error.code`, `message`, `details`, `request_id`; `X-Request-ID` соответствует body. Сохранить lowercase текущие общие codes; машинная специализация — `details.reason_code`. Для нового 429 расширить mapping/OpenAPI в последующей реализации явно, иначе текущий handler даст `http_error`.
- Причина: object `{code: string, message: string}`. Программная логика по code; message можно локализовать. Никаких DB URLs, exception internals или полного upstream response.
- Удачный resolve не вычисляет путь, не обещает связность и не сохраняет scenario/result. Search не даёт разрешение на маршрут. Повторная backend validation обязательна.

### 6.2 `GET /api/v1/data-packs/{id}/capabilities`

Request: `GET /api/v1/data-packs/eu-nl-de-be-2024/capabilities` (без body). `id` обяз., непустая строка до 100 символов, известный pack ID. Вход не может задавать provider URL или обходить readiness.

**200 fixture**: полный EU graph готов, EU analytics не импортирована, Photon configured, его сеть ещё не проверена. 1000 m — только гипотеза draft fixture, не уже применённая настройка.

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
    "bbox": [4.3, 49.9, 8.9, 52.0],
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
    "routing": {"state": "ready", "reasons": []},
    "analytics": {"state": "unavailable", "reasons": [{"code": "eu_releases_missing", "message": "Нужен полный импорт EU sources"}]},
    "ml": {"state": "unsupported", "reasons": [{"code": "eu_ml_not_validated", "message": "Нет принятой EU модели"}]},
    "scenarios": {
      "read": {"state": "ready", "reasons": []},
      "write": {"state": "ready", "reasons": []},
      "blocking": {"state": "ready", "reasons": []},
      "manual_risk": {"state": "unsupported", "reasons": [{"code": "risk_context_unavailable", "message": "EU risk override недоступен"}]}
    },
    "geocoding": {
      "state": "unknown",
      "reasons": [{"code": "provider_not_probed", "message": "Сеть Photon ещё не проверена"}],
      "provider": "photon",
      "mode": "explicit-search"
    }
  }
}
```

`ready` — **только базовый shortest routing по поддерживаемому существующему способу ввода**, не «всё работает». Предлагается для совместимости с формулировкой W17; предпочтение №2 между `ready` и более явным `routing_ready` зафиксировать до принятия. Draft endpoint policy не разрешает включить новую адресную форму в production: до утверждения threshold UI работает с fixtures, route node API сохраняется.

| Поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| `id`, `ready` | string / bool, обяз. | Active pack, summary shortest readiness |
| `graph` | object либо null, обяз. | Null при отсутствии snapshot; не брать graph identity из Eurostat manifest |
| `graph.graph_version`, `network_release_id`, `policy_version` | Непустые strings, обяз. при graph; policy_version nullable для старого US graph | Точная identity loaded snapshot; network string |
| `coverage` | object либо null, обяз. | Нет достоверной геометрии — null с reason, не мировой bbox |
| `coverage.bbox` | 4 конечных numbers `[minLon,minLat,maxLon,maxLat]`, обяз. при coverage | WGS84, упорядочены, без antimeridian; предварительная территория |
| `coverage.kind` | enum `synthetic`, `extract`, `major-road-corridor`, обяз. | Источник смысла границы |
| `coverage.synthetic`, `note` | bool / string, обяз. | Честная маркировка данных/ограничений |
| `endpoint_policy` | object либо null, обяз. | Null если ещё не выбрана policy; координатный flow тогда не включать |
| `version`, `status` | string / enum `draft`,`active`, обяз. | Версионирование порога отдельно от graph |
| `max_snap_distance_m` | finite positive number, обяз. при policy | Серверная per-pack настройка, клиент не увеличивает |
| `distance_metric` | literal `haversine-to-endpoint`, обяз. | Не расстояние до линии/не drive distance |
| `destination_mode` | enum `node`,`arrival-state-set`, обяз. | EU multi-target semantics |
| `capabilities` | object, обяз.; routing, analytics, ml, scenarios, geocoding обяз. | Ни одну функцию не выводить из другого флага |
| Общий capability | `state`: `ready`,`unavailable`,`unsupported`,`unknown`; `reasons`: array, обяз. | Ready → пустые reasons, другое → ≥1 причины. Unsupported — сознательно нет, unavailable — dependency сейчас отсутствует, unknown — не проверено |
| `scenarios` | read/write/blocking/manual_risk, каждый общий capability, обяз. | Разделить чтение, публикацию и native overlay; policy Origin проверяется на запросе |
| `geocoding.provider`, `mode` | enum `photon`,`demo-catalog`, nullable provider если не configured; mode `explicit-search`, обяз. | Configured ≠ live-ready, публичный URL пользователю не нужен |

Readiness predicates проектировать отдельно и без изменения данных:

| Функция | Положительное доказательство | Примеры причин отказа |
|---|---|---|
| Routing | Manifest и loaded graph identity совпали, nonempty snapshot, нужные native методы доступны, self-check | `graph_not_loaded`, `native_unavailable`, `snapshot_mismatch` |
| Analytics dev-mini | DB ready + доступен сохранённый совместимый context/period; capability означает возможность выбрать context, не готовность любой выборки | `database_unavailable`, `analytics_context_missing`; `routing_data_pack` остаётся null |
| Analytics Houston | Только собственный доказанный сохранённый context; не подставлять dev-mini | `analytics_context_missing` / `analytics_not_supported` |
| Analytics EU | Проверены pinned release metadata, mapping и completeness read-only, отдельная bounded проверка с коротким cache; не весь GeoJSON на каждый GET | `eu_releases_missing`, `eu_release_mismatch`, `database_unavailable` |
| ML dev-mini | Trusted bundle, совместимый repository/context; без hazard контекста — `unknown`/`risk_context_required`, пока нет безопасного preflight | `model_unavailable`, `features_missing`, `risk_context_required`, `prediction_store_unavailable` |
| ML Houston/EU | Houston только существующая approval policy; EU unsupported | `houston_model_not_approved`, `eu_ml_not_validated` |
| Scenario read/write | `_enabled` gates, DB migration/schema/необходимые права проверены без публикации dummy record; без проверки прав — unknown | `scenario_disabled`, `database_unavailable`, `write_not_verified`, `origin_not_allowed` |
| Scenario blocking | Routing + `scenario_path` callable + persistence доступна для API исполнения | `scenario_native_unavailable` |
| Geocoding | Demo catalog локально валиден; Photon configured и недавний реальный transport outcome, иначе unknown | `geocoder_not_configured`, `provider_not_probed`, `provider_rate_limited`, `provider_unavailable` |

Known pack с частью зависимостей down →200 и причины; unknown pack →404. Corrupt server config, не позволяющий построить честный capability ответ, →503; отсутствие БД не должно скрывать доступный file-based shortest. Capability GET не делает inference, ETL, training, scenario writes или публичный поиск. State — наблюдение, последующие route/search всё равно проверяют зависимости заново.

**404 example:** `GET /api/v1/data-packs/missing-pack/capabilities`:

```json
{"error":{"code":"not_found","message":"Unknown data pack","details":{"reason_code":"unknown_data_pack","data_pack":"missing-pack"},"request_id":"w17-cap-404"}}
```

**503 example:** `GET /api/v1/data-packs/dev-mini/capabilities`, invalid server capability configuration:

```json
{"error":{"code":"service_unavailable","message":"Capabilities are temporarily unavailable","details":{"reason_code":"capability_configuration_invalid","data_pack":"dev-mini"},"request_id":"w17-cap-503"}}
```

### 6.3 `GET /api/v1/geocoding/search`

Request example: `GET /api/v1/geocoding/search?data_pack=dev-mini&q=Учебный%20терминал&limit=5&lang=ru`.

| Query поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| `data_pack` | string, обяз., известный pack, max 100 | Выбор territory/provider policy, не DB fallback |
| `q` | string, обяз., trim, 3–200 Unicode characters после нормализации, без control chars | Явный поиск, пустой/короткий запрос →422 и **без upstream** |
| `limit` | integer, опц., default 5, диапазон 1…5 | Максимум возвращаемых кандидатов; не unlimited lookup |
| `lang` | string, опц., default `en`, allowlist `en`,`ru`,`de`,`nl`,`fr` | Cache key и язык label; при отсутствии перевода provider может вернуть local name |

**200 demo fixture:** координаты взяты из node 1, название предлагаемое учебное.

```json
{
  "data_pack": "dev-mini",
  "query": "Учебный терминал",
  "provider": "demo-catalog",
  "candidates": [{
    "id": "demo:dev-mini:1",
    "label": "Учебный терминал A · синтетический объект",
    "lat": 29.75,
    "lon": -95.4,
    "source": {"provider":"demo-catalog","object_id":"1","attribution":"Freight Disruption Radar synthetic fixture","attribution_url":null},
    "coverage": "inside",
    "synthetic": true
  }]
}
```

**200 Photon normalization fixture:** искусственный provider response для проверки формата, **не проверенный реальный адрес/OSM object**. В рабочий набор Houston заменить результатом проверки №1.

```json
{
  "data_pack": "osm-houston-downtown",
  "query": "Fixture Houston address",
  "provider": "photon",
  "candidates": [{
    "id": "photon:N:123456",
    "label": "Fixture Houston address, Houston, US",
    "lat": 29.753,
    "lon": -95.371,
    "source": {"provider":"photon","object_id":"N:123456","attribution":"© OpenStreetMap contributors","attribution_url":"https://www.openstreetmap.org/copyright"},
    "coverage": "inside",
    "synthetic": false
  }]
}
```

`synthetic=false` в последнем fixture означает категорию данных provider, а не подтверждение истинности тестового адреса; filename/описание обязательно маркируют fixture. Для UI разработки предпочтительнее demo fixture выше, чтобы не выдавать тестовую строку за адрес.

| Response поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| `data_pack`, `query`, `provider` | string, обяз.; provider enum выше | Echo нормализованного запроса и выбранного backend provider |
| `candidates` | array 0…limit, обяз. | Порядок provider сохраняется после безопасного dedupe; нет автоматического выбора |
| `candidate.id`, `label` | непустые string, обяз., id≤256, label≤500 | Opaque identity и безопасный plain-text label; HTML не рендерить |
| `lat`, `lon` | Coordinate scalars, обяз. | Исходная точка кандидата, ещё не snapped point |
| `source` | object, обяз.: provider string, object_id string, attribution string, attribution_url string/null | Provenance; для Photon OSM type/id в string без потери int64; URL только известная attribution link |
| `coverage` | enum `inside`,`outside`,`unknown`, обяз. | Bbox eligibility, не route validation. Для corridor inside всё ещё требует resolve |
| `synthetic` | bool, обяз. | Demo всегда true; реальные providers не смешивать с каталогом |

В draft выбирается **bbox-filter** для real pack: Photon получает backend-controlled bbox; дополнительно post-filter. Outside candidates наружу не выдаются, поле `outside` оставлено для альтернативного согласуемого UX и fixtures; если выбрано показывать outside — №2 явно disabled candidate. До согласования outside не selectable. Если после фильтра пусто, вернуть 200 `candidates:[]` — это отсутствие кандидатов в территории, а не сбой сервиса.

**200 empty:** тот же request с `q=zzzz-no-such-demo-object`:

```json
{"data_pack":"dev-mini","query":"zzzz-no-such-demo-object","provider":"demo-catalog","candidates":[]}
```

**422 invalid:** `GET /api/v1/geocoding/search?data_pack=dev-mini&q=ab`:

```json
{"error":{"code":"invalid_request","message":"Query must contain 3 to 200 characters","details":{"reason_code":"invalid_query","field":"q"},"request_id":"w17-search-422"}}
```

**429:** тот же допустимый search, backend limiter или upstream Photon throttling; ответ с `Retry-After: 2`:

```json
{"error":{"code":"rate_limited","message":"Address search is temporarily rate limited","details":{"reason_code":"provider_rate_limited","provider":"photon","retry_after_seconds":2},"request_id":"w17-search-429"}}
```

**503 timeout:** `GET /api/v1/geocoding/search?data_pack=osm-houston-downtown&q=Fixture%20Houston%20address`:

```json
{"error":{"code":"service_unavailable","message":"Address service is unavailable; use coordinates or retry","details":{"reason_code":"geocoder_timeout","provider":"photon","retryable":true},"request_id":"w17-search-503"}}
```

Другие 503 reasons: `geocoder_unavailable` (connection/5xx), `geocoder_bad_response` (malformed/oversized payload), `geocoder_not_configured` (retryable=false). Не маскировать ни один из них как empty 200. Unknown pack →404, provider не вызывается. На 429/503 выбранные ранее валидные координаты не уничтожать, новый поиск имеет отдельный status.

### 6.4 `POST /api/v1/route-endpoints/resolve`

Request: `POST /api/v1/route-endpoints/resolve`, `Content-Type: application/json`.

```json
{
  "data_pack": "eu-nl-de-be-2024",
  "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
  "network_release_id": "2026110803",
  "endpoint_policy_version": "w17-eu-draft-1",
  "origin": {"lat":51.94,"lon":4.435},
  "destination": {"lat":51.4546,"lon":6.7803}
}
```

| Request поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| `data_pack` | string, обяз., known pack, max100 | Территория, никакого default dev-mini при ошибке |
| `graph_version` | string, обяз., nonblank≤200 | Ожидаемая версия; stale →409 |
| `network_release_id` | positive signed-int64 string, обяз. | Отличить переимпорт/иной release при совпавшем имени graph |
| `endpoint_policy_version` | nonblank string≤200, обяз. | Не принять старый max distance после смены политики; mismatch →409 |
| `origin`, `destination` | Coordinate, обяз. | Координаты адреса/клика/ручного ввода. В этот draft node IDs и address strings не входят; старый route ID API остаётся |

**200 response fixture** на controls Rotterdam→Duisburg, при условно активированной draft policy 1000 m в тестовой конфигурации:

```json
{
  "data_pack": "eu-nl-de-be-2024",
  "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
  "network_release_id": "2026110803",
  "endpoint_policy_version": "w17-eu-draft-1",
  "valid": true,
  "origin": {
    "valid": true,
    "input": {"lat":51.94,"lon":4.435},
    "snapped": {"lat":51.93924,"lon":4.4293618},
    "snap_distance_m": 395.6336704849355,
    "max_snap_distance_m": 1000.0,
    "physical_node_id": "10020927641",
    "node_ids": ["712655440475846078"],
    "mode": "neutral-origin",
    "reason": null
  },
  "destination": {
    "valid": true,
    "input": {"lat":51.4546,"lon":6.7803},
    "snapped": {"lat":51.4501297,"lon":6.7787643},
    "snap_distance_m": 508.33743996364376,
    "max_snap_distance_m": 1000.0,
    "physical_node_id": "79526894",
    "node_ids": ["5583644712853929487","7904885825345580306"],
    "mode": "arrival-state-set",
    "reason": null
  }
}
```

Для US `mode="node"`, `node_ids` содержит ровно один ID, `physical_node_id` равен ему. Для EU origin всегда один neutral start; destination — весь сохранённый target set физического endpoint. `node_ids` сортировать по signed integer, не lexicographically. Не сокращать до первого ID и не выбирать incoming approach от имени пользователя.

| Response поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| Identity fields | Как request, обяз. | Фактическая server identity, equality с request до разрешения |
| `valid` | bool, обяз.; AND двух endpoints | Resolve не обещает достижимость пути |
| `origin`,`destination` | EndpointResult, обяз. | Отдельные результаты A/Б |
| `EndpointResult.valid` | bool, обяз. | Можно передать точку в routing validation |
| `input`,`snapped` | Coordinate / Coordinate либо null, обяз. | Не путать пользовательскую и сетевую точку |
| `snap_distance_m` | finite number≥0 либо null, обяз. | Null если не искали endpoint; метры Haversine |
| `max_snap_distance_m` | finite positive number, обяз. | Server policy для UI; сравнение до округления |
| `physical_node_id` | signed-int64 string либо null, обяз. | Provenance физической точки, не замена node IDs |
| `node_ids` | array canonical signed-int64 strings, обяз.; unique, ≥1 для valid; пусто для invalid | Допустимые search states. Для rejected endpoint не отдавать usable targets |
| `mode` | enum `node`,`neutral-origin`,`arrival-state-set`, обяз. | Семантика endpoint по pack/стороне |
| `reason` | Reason либо null, обяз. | Null только при valid, иначе код и короткая причина |

Алгоритм policy: known pack → expected graph/network/policy identity → finite coordinates → agreed coverage check → nearest по прежнему Haversine/tie rule → distance threshold → endpoint results. Ровно threshold допустим, threshold+ε нет; расчёт в полной точности, округление только UI. Для EU neutral start и targets берутся из **одной** физической группы. Нельзя расширять snap radius или подбирать другой компонент, чтобы принудительно найти путь.

Выбор HTTP semantics: draft **422** при отказе любого endpoint; `details.resolution` содержит оба результата и `valid=false`, чтобы UI показал A/Б и пригодную другую сторону. Это бизнес-validation, отличается от schema 422. Альтернатива 200 valid=false возможна только после явного изменения draft с №2; не поддерживать одновременно две формы.

**422 outside coverage:** request с теми же identity и origin `{lat:0,lon:0}`; destination — Duisburg из success:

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
        "origin": {"valid":false,"input":{"lat":0,"lon":0},"snapped":null,"snap_distance_m":null,"max_snap_distance_m":1000.0,"physical_node_id":null,"node_ids":[],"mode":"neutral-origin","reason":{"code":"outside_coverage","message":"Точка A вне территории"}},
        "destination": {"valid":true,"input":{"lat":51.4546,"lon":6.7803},"snapped":{"lat":51.4501297,"lon":6.7787643},"snap_distance_m":508.33743996364376,"max_snap_distance_m":1000.0,"physical_node_id":"79526894","node_ids":["5583644712853929487","7904885825345580306"],"mode":"arrival-state-set","reason":null}
      }
    },
    "request_id": "w17-resolve-422"
  }
}
```

Второй fixture отказа: coordinate внутри bbox, nearest distance > threshold → тот же envelope/resolution, rejected endpoint `reason.code="snap_distance_exceeded"`, `snapped` и фактическая `snap_distance_m` могут быть диагностическими, но `node_ids=[]` и valid=false. Конкретную real in-bbox far coordinate вычислить из snapshot с №1; до этого использовать маленький generated graph fixture, не выдавать выдуманный distance за измерение Houston.

**409 stale:** request из success с `graph_version="old-version"`:

```json
{"error":{"code":"context_conflict","message":"Graph identity changed; reload capabilities","details":{"reason_code":"graph_identity_mismatch","data_pack":"eu-nl-de-be-2024","expected":{"graph_version":"old-version","network_release_id":"2026110803"},"actual":{"graph_version":"eu-osm-corridor-20261108-56f41ba47f7c-v2","network_release_id":"2026110803"}},"request_id":"w17-resolve-409"}}
```

**503 known pack without graph:** тот же корректный request, EU не зарегистрирован в registry, но pack известен по catalog:

```json
{"error":{"code":"service_unavailable","message":"Routing snapshot is not loaded","details":{"reason_code":"graph_not_loaded","data_pack":"eu-nl-de-be-2024","retryable":false},"request_id":"w17-resolve-503"}}
```

Unknown pack →404 (`unknown_data_pack`); malformed coordinate / bool / NaN / extra fields →schema 422 (`invalid_request`, `details.errors`, без native call). Resolve требует loaded validated snapshot и active policy; native binary для геометрической привязки не обязателен. Если native нет, resolve может пройти, capabilities.routing будет unavailable, а calculate вернёт явный 503. Никакого Python route fallback.

### 6.5 Совместимость с существующими route/scenario API

В Д2/D3 общий `validate_and_resolve_endpoints(snapshot, request, policy)` должен использоваться и baseline `compare_shortest_route`, и `run_scenario_route`, и отдельным diagnostics controller. Без `scenario_id` старый node-ID request сохраняется. Explicit node IDs проходят canonical/int64/membership validation; произвольная distance policy к ним не применяется, так как исходной coordinate нет.

**Критическая передача №2:** после EU resolve UI сохраняет `node_ids` для отображения/проверки identity, но в старый `/routes/compare` отправляет исходные **координаты**, чтобы `_resolve_destination` сохранил весь набор states. Нельзя отправлять `destination_node_id=node_ids[0]`, нельзя добавлять `destination_node_ids` в текущий RouteCompareRequest без отдельного согласования. Обычный и сценарный запрос повторно валидируют исходные coordinates; клиентскому `valid=true` не доверяют.

Существующий route request пока не передаёт graph identity. Для гонки resolve→route в Д1 подготовить решение с №2: предпочтительно additive `If-Routing-Graph-Version`, `If-Routing-Network-Release`, `If-Endpoint-Policy-Version` headers, одинаковые для baseline/scenario/diagnostics; при заданных несовпадениях 409, при отсутствии сохранить legacy mode и валидировать текущий snapshot. Это **предложение**, не новый принятый header contract; альтернатива — additive expected-context в body с обновлением schemas/consumer/OpenAPI. До принятия UI сверяет ответ graph_version, очищает stale result и повторяет resolve, но это не объявляется server-side защитой от всех identity races.

Сохранить: route shape v2, lowercase error envelope, scenario UUIDs, X-Scenario-Result-ID в success и unreachable, immutable saved GET, directed overlay, zero route с null geometry, risk guards. Невалидная coordinate —422 до native/save; валидные endpoints без пути —404 unreachable по прежней orchestration, а не snap error. После изменения политик уже сохранённый result читается как исторический, не пересчитывается.

## 7. Основа геокодера: границы, конфигурация, отказоустойчивость

### Официальные условия и выбранный provider

Проверены 23.11.2026: [официальный Photon README, Demo server](https://github.com/komoot/photon#demo-server), [официальный API](https://github.com/komoot/photon/blob/master/docs/api-v1.md). Public demo разрешает умеренное использование, может ограничить/заблокировать нагрузку, не гарантирует доступность и стабильность. Числовой разрешённый RPS Photon не публикует. Для постоянной нагрузки нужен собственный/договорный экземпляр. Планируемые ниже лимиты — наша инженерная гипотеза, не квота provider.

[Официальная Nominatim Usage Policy](https://operations.osmfoundation.org/policies/nominatim/) проверена отдельно: public endpoint имеет максимум 1 request/s суммарно на приложение, требует идентификации и attribution, запрещает autocomplete и систематические запросы. Автоматической замены Photon публичным Nominatim **нет**. При отказе Photon остаются координаты/клик, retry или отдельно выбранный configured provider. Это решение сохраняет базовый Photon adapter из W17.

### Предлагаемые компоненты и интерфейсы будущего Д1

| Компонент | Граница / interface | Чего не делает |
|---|---|---|
| `GeocodingService` | `search(data_pack, query, language, limit) -> SearchResult`; injected provider/transport/cache/clock/limiter | Не строит маршруты, не выполняет ETL, не пишет БД |
| `GeocodingProvider` protocol | `search(query, language, limit, bbox) -> provider features` либо typed failure | Не знает FastAPI Request/Response и state UI |
| `PhotonProvider` | Fixed configured `/api`, query params q/lang/limit/bbox; raw bytes bounded, total deadline | Не принимает пользовательский URL, не следует произвольным redirects |
| `normalize_photon` | FeatureCollection Points → Candidate DTO; mapping properties и source attribution | Не превращает invalid payload в fake empty success |
| `DemoCatalogProvider` | Локальный поиск по учебным labels/aliases, stable namespace `demo:dev-mini:<id>` | Не посылает реальные адреса в Photon для synthetic graph |
| Endpoint resolver | Отдельная routing policy; принимает координаты, snapshot, ожидаемую identity | Не зависит от candidate ID/cache, не доверяет label provider |

DTO/interfaces можно держать в `backend/app/geocoding.py` и отдельном provider package; внутренние DTO не должны автоматически менять действующий OpenAPI. Typed failures foundation: `GeocodingRateLimited(retry_after_seconds, source)`, `GeocodingTimeout`, `GeocodingUnavailable`, `GeocodingBadResponse`, `GeocodingNotConfigured`; HTTP mapping находится в service/controller, не в normalizer. Конкретный HTTP transport выбрать из уже locked клиента: **pyproject использует `httpx2`, не `httpx`**. Перед использованием проверить actual import/API/MockTransport в locked env; не добавлять импорт отсутствующего `httpx` по привычке. Если нужен иной transport, сначала dependency decision, затем обновление locks/review; это не скрытая часть 2 ч. Для sync FastAPI handler допустим sync injected transport; выбранную concurrency модель закрепить до wiring, не блокировать event loop.

### Предлагаемые server settings (должны пройти review)

| Имя | Тип / initial default | Валидация и применение |
|---|---|---|
| `GEOCODING_PROVIDER` | enum `photon` / `off`, default `off` вне явной demo config | Demo pack всегда локальный catalog; invalid значение — config error |
| `GEOCODING_PROVIDER_URL` | URL, например `https://photon.komoot.io` | Server-only; https, либо явно local http для fixtures/self-host; без credentials/query/fragment. Fixed API path, redirects off; URL не попадает в client bundle |
| `GEOCODING_TIMEOUT_SECONDS` | finite positive float, proposed 5 | Общий deadline ≤5 s, connect budget proposed 1 s, read в остатке; верхний предел настройки 10 s |
| `GEOCODING_CACHE_TTL_SECONDS` | int, proposed 300 | 1…3600 s, ограниченный TTL; для empty proposed 30 s |
| `GEOCODING_CACHE_MAX_ENTRIES` | int, proposed 256 | 1…10000, LRU; память не растёт без границ |
| `GEOCODING_RATE_LIMIT_RPS` | positive float, proposed 1 | **Наш** общий upstream limiter, burst=1; no requests while cooldown, без бесконечной очереди |
| `GEOCODING_USER_AGENT` | строка с идентификацией проекта, без secrets | Если контакт нужен — согласовать действительный, не выдумывать email |

Max response body proposed 256 KiB, parsing limit 50 features, выдача ≤5; слишком большой body — typed `bad_response`. Config/env читаются через единый settings layer с precedence process env > dotenv > default; тесты получают explicit settings и не читают личный dotenv. Provider/client создаётся один раз и корректно закрывается при shutdown; import и capabilities GET не запускают public search. Client base `/api/v1` — отдельная настройка, не Photon URL.

Cache key: provider identity/config version + pack + graph/coverage policy version + Unicode-normalized query + lang + limit. Unicode NFKC/trim/collapse spaces; для matching можно casefold, display/query echo сохраняют понятную строку. Не кэшировать plaintext адреса в постоянных логах. Cache volatile/in-process без новой таблицы; positive TTL 300 s, empty TTL 30 s; 429/timeout/malformed/5xx не кэшируются как данные. Single-flight одного key предотвращает duplicate upstream calls, общий limiter действует и для разных keys. Cached response не потребляет upstream quota.

При 429: безопасно разобрать Retry-After seconds/date, ограничить maximum cooldown (например 60 s), вернуть 429 и Retry-After; не блокировать request очередью. Без корректного Retry-After — собственный cooldown 2 s. Отдельно code `local_rate_limited` для собственного limiter. Автоматические retries в request path не включать: один upstream attempt/явный retry пользователя. Timeout/connect/5xx →503, сообщение и retryable; пустой валидный FeatureCollection →200 empty. Отдельно malformed root, wrong geometry, invalid coordinates: broken root/all-invalid nonempty response →503 bad_response; частично корректные features можно отфильтровать с counter, без координат по умолчанию `(0,0)`.

Один process limiter достаточен только для локального single-worker Compose. При нескольких workers/replicas суммарный RPS умножится: до публичного deployment нужна общая квота/limiter service или один gateway; не обещать global rate limit по in-memory объекту. Никаких Redis/DB migrations в Д1.

Нормализация Photon: Point.coordinates `[lon,lat]` проверяются на type/range/finiteness; `properties.name`, housenumber/street/city/postcode/country формируют plain-text label с удалением повторов. Нет name — допустим label из street+house+city; вообще нет идентифицирующей информации — feature отклонить. OSM type/id конвертируются без float, dedupe по source identity + coordinate; stable fallback ID для feature без OSM identity должен быть детерминированным fingerprint координат/label, а не случайным и не имитацией node ID. Никогда не угадывать router ID из OSM candidate ID.

### Dev-mini

Первый fixture catalog: «Учебный терминал A» → node `"1"`, `{lat:29.75,lon:-95.4}`; «Учебный терминал Б» → node `"6"`, `{lat:29.75,lon:-95.34}`. Дополнительные объекты — только существующие nodes 2–5, aliases и labels проверяет №1. На UI всегда synthetic; неизвестная строка → empty, без Photon fallback. Catalog entries bound к `dev-mini-v1`; test сравнивает координаты/IDs с snapshot. Threshold demo нужен отдельно: не переносить Houston bbox/500 m вслепую; минимум тестов — точные catalog coordinates с zero snap, плюс явный отказ далеко за учебной схемой.

### Offline test matrix основы

| Case | Fixture/действие | Ожидаемая проверка |
|---|---|---|
| 2 кандидата / неполные properties / multilingual | Raw FeatureCollection, missing name/address parts | Понятные labels, не первый auto-selected; `[lon,lat]` не перепутан |
| IDs | Positive/negative large OSM IDs в raw integer | Source strings без округления, candidate ID не router ID |
| Некорректная geometry | LineString/null/NaN/bool/out-of-range и all-invalid response | Нет guessed coordinates; typed bad response при полностью broken payload |
| Empty | `features:[]` | 200 пусто, negative TTL, отдельный от unavailable |
| Coverage | Inside/outside Houston, EU bbox без сети | Search prefilter не заявляет resolved=true; независимый resolver test |
| Cache | Два одинаковых запроса + fake clock TTL+ε + разные pack/lang/limit | 1 upstream до TTL, после TTL снова вызов; нет cross-pack leakage |
| Rate limit | Разные keys одновременно, burst=1; 429 с/без Retry-After | Не больше configured attempts, cooldown/retry header, нет скрытых retry |
| Network | Timeout/connect error/503/malformed/oversized | Typed reasons, никакого success-empty, recovery после retry |
| Demo | Exact node1/node6, unknown alias, graph mismatch | Локальный каталог, 0 public calls; synthetic metadata |
| Lifecycle/privacy | Fake transport close + captured logger | Закрытие один раз; нет полного q/адресов/credentials в обычных logs |

Public network calls в pytest запрещены injected transport fixtures. Live smoke отделён от suite: один открытый адрес №1, записать дату/provider/config, ответ и нормализацию без приватных данных; отсутствие сети — fail/unavailable в live checklist, а не pass на fixture.

## 8. Команды, окружение и ограниченная диагностика baseline

### 8.1 Требования и изоляция

Будущие команды запускать из чистого checkout дневной ветки **без скопированного личного `.env`**, в отдельной PowerShell-сессии/процессе, Python 3.11.7 (или согласованная 3.11–3.13), uv, Node **24.x**, Git. Для native отдельно CMake≥3.25/C++20/Ninja либо рабочий Windows generator, для DB/native E2E — Docker/PostGIS и новый Compose project на свободных портах/новых volumes. Не выполнять `alembic upgrade` на личной DB и не использовать обычный проект/его volumes.

Если нельзя создать checkout без `.env`, для unit процесса до импорта приложения очистить DB-related entries в **копии env** и после импорта settings очистить in-memory `_DOTENV`; файл не менять. Простое `Remove-Item Env:DATABASE_URL` недостаточно из-за dotenv fallback. Не печатать environment dump, connection strings или credentials.

```powershell
# В отдельной тестовой сессии, корень чистого checkout
git status --porcelain=v1
git rev-parse HEAD
python --version
uv --version
node --version
$env:UV_PROJECT_ENVIRONMENT = Join-Path (Get-Location) 'build/w17-day1-venv'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
uv sync --frozen --all-extras
if ($LASTEXITCODE -ne 0) { throw 'Locked setup failed; preserve log, do not relax lock' }
uv run --frozen --no-sync python -c "import sys,importlib.metadata as m; print(sys.executable); print({k:m.version(k) for k in ['fastapi','starlette','anyio','httpx2','pydantic','pytest']})"
```

Lock сейчас: FastAPI 0.141.1, Starlette 1.6.0, AnyIO 4.15.1, httpx2 2.13.1, Pydantic 2.13.5, pytest 9.1.1, Numba 0.68.1, llvmlite 0.50.0. Их фактическую установку записать отдельно; managed host не объявлять locked env. Не выполнять pip upgrade/downgrade ради обхода зависшего теста. Установка ограничена стартовым интервалом; при холодном download >10 минут записать infrastructure gap, продолжить contracts и вернуть среду в выделенный резерв/Д2.

### 8.2 HTTP test: не более 20 минут исследования в Д1

Подозреваемые причины — гипотезы: TestClient/AnyIO transport/thread startup/shutdown, импорт/build registry, внешняя конфигурация или plugins. Сам тест mock-ит DB calls, поэтому наличие DB не требуется; это не повод подключать личную базу. `create_app` и global `app=create_app()` при import могут создавать registry/risk service, их время выделить отдельно.

Порядок:

1. Из locked environment запустить только `backend/tests/test_mvp.py::test_mvp_validates_context_and_never_falls_back`, verbose, без посторонних pytest plugins, отдельным дочерним процессом: stack dump через 30 s, wall deadline **90 s**.
2. Если pass — сохранить exit/JUnit и перейти к HTTP group. Это pass конкретного mocked HTTP test, не DB/native E2E.
3. Если timeout/fail — сохранить stdout/stacks и последнюю фазу. Единственный диагностический повтор в оставшемся бюджете с раздельными метками import/create_app/client-enter/request/client-exit; минимальный FastAPI live TestClient smoke выполняется отдельно, каждый ≤60 s. Не менять исходный test/runtime для маскировки.
4. По stack выяснить, где ожидание: import, native graph, portal/thread/request или shutdown. При необходимости сравнить real uvicorn `/health/live` в isolated process без DB (один smoke ≤60 s). Такой smoke не заменяет зависший regression test.
5. К T+30 минут завершить исследование независимо от результата, записать blocker, версии, reproducer, что не проверено, next diagnostic owner. Зависший nodeid остаётся открытым gate. Остальные unit проверки разрешено выполнить отдельно с явным списком исключений; **API healthy/CI green из этого не следует**.

Исполнимый subprocess guard (код только в документе; для будущего запуска скопировать в указанную чистую сессию). Он очищает дочернее окружение и dotenv-memory, не изменяет файлы настроек; stdout/JUnit попадут только в ignored evidence. На timeout завершает свой дочерний процесс, а не все Python в системе:

```powershell
@'
import os, subprocess, sys
from pathlib import Path
out = Path('data/processed/w17-day1')
out.mkdir(parents=True, exist_ok=True)
env = dict(os.environ)
for key in list(env):
    if key.startswith(('DATABASE_', 'ALEMBIC_', 'POSTGRES_', 'PG', 'RISK_', 'MODEL_', 'ROUTING_', 'SCENARIO_')) or key in ('APP_ENV', 'PYTHONPATH', 'PYTEST_ADDOPTS', 'PYTEST_PLUGINS'):
        env.pop(key, None)
env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
code = '''
import faulthandler
faulthandler.enable()
faulthandler.dump_traceback_later(30, repeat=True)
from backend.app import settings
settings._DOTENV.clear()
import pytest
raise SystemExit(pytest.main([
    'backend/tests/test_mvp.py::test_mvp_validates_context_and_never_falls_back',
    '-vv', '-s', '--tb=short',
    '--junitxml=data/processed/w17-day1/http.xml'
]))
'''
with (out/'http.log').open('w', encoding='utf-8') as log:
    proc = subprocess.Popen([sys.executable, '-u', '-c', code], env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        exit_code = proc.wait(timeout=90)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
        print('TIMEOUT: HTTP regression remains unverified; inspect http.log')
        raise SystemExit(124)
print('HTTP exit:', exit_code)
raise SystemExit(exit_code)
'@ | uv run --frozen --no-sync python -
```

`proc.kill()` достаточен для этого unit-test процесса без запуска сервисов; если diagnostic smoke запускает uvicorn, он получает собственный PID и отдельный cleanup. Не переносить отсутствие DB env из unit harness в DB tests, где нужен explicit disposable URL.

### 8.3 Порядок проверок и граница доказательств

Ниже команды будущего выполнения после установки и изоляции. Запускать последовательно до первого сбоя группы; последующие независимые группы допускаются с отдельным статусом. На каждую группу внешний wall timeout (unit 180 s, HTTP 120 s); `-o faulthandler_timeout=30` даёт stack dump, **сам по себе не прерывает процесс**. Для caps использовать подход `subprocess.wait(timeout=...)` выше. Полный suite не обещан внутри 20-минутного окна.

```powershell
# Read-only, не capture и не export_openapi
uv run --frozen --no-sync python -m scripts.verify_backend_freeze --check docs/release/backend-freeze.json
uv run --frozen --no-sync python -m scripts.verify_router_freeze --check docs/routing/router-freeze.json
uv run --frozen --no-sync python -m scripts.verify_week16_db --files-only

# Короткий unit/contract набор, без personal DB; fake adapter явно отмечен в report
uv run --frozen --no-sync python -m pytest backend/tests/test_contract_schemas.py backend/tests/test_openapi_snapshot.py backend/tests/test_routing_adapter.py backend/tests/test_week10_eu_risk_guard.py backend/tests/test_week12_houston_guard.py backend/tests/test_scenario_routing_guard.py backend/tests/test_migration_readiness.py etl/tests/test_manifest.py ml/tests/test_features.py -q -rs -o faulthandler_timeout=30

# HTTP после отдельной диагностики, тот же чистый процесс/settings isolation
uv run --frozen --no-sync python -m pytest backend/tests/test_mvp.py backend/tests/test_api_errors.py backend/tests/test_app.py backend/tests/test_scenarios_validation.py -q -rs -o faulthandler_timeout=30
```

Ветвь fixture foundation Д1 после добавления новых tests запускает `backend/tests/test_geocoding.py` отдельно (файла сейчас нет). Capabilities/resolver tests добавляются при реализации Д2; предложенные имена: `test_data_pack_capabilities.py`, `test_route_endpoints.py`. Проверять поведение, не текст присутствия «Photon» в файле.

| Группа | Существующие tests / команды | Что реально доказывает и когда |
|---|---|---|
| Unit adapter | `test_routing_adapter.py` | FakeRouterGraph wiring/serializing, **не compiled C++** |
| Contract/guards | `test_contract_schemas.py`, `test_openapi_snapshot.py`, `test_mvp.py`, `test_week10_eu_risk_guard.py`, `test_week12_houston_guard.py` | Schema/current guards; HTTP отдельно довести до завершения |
| ETL states | `etl/tests/test_eu_turn_endpoints.py`, `test_eu_ambiguous_turns.py`, `test_eu_road_graph.py`, `test_road_graph_provider.py` | Turn-state producer/loader, часть tests skip без native; `-rs` и real count обязательны |
| ML context | `ml/tests/test_postgres_inference.py`, `test_inference.py`, `test_week12.py` | Включает mocked repository checks; не все tests с postgres в имени требуют живую DB, inspect markers |
| Native consumer | `test_native_routing_e2e.py`, `test_scenarios_native.py`, `test_scenario_overlay_boundary.py`, `test_scenario_workspace_integration.py` | Настоящий импортируемый binary; часть E2E использует fixed probabilities, не заявлять real model inference |
| Full EU | `test_week10_eu_routing.py::test_full_eu_release_six_routes_versions_and_risk_guard` | Полный архив + target sets + native controls; материализация не в личный existing output. Д1 запуск только если среда готова и укладывается, иначе Д2/Д4 |
| DB/native/model E2E | `test_scenarios_e2e.py`, `test_week8_db_native_e2e.py`, `test_week12_scenario_ml_e2e.py`, `test_mvp_db.py`, `test_week10_eu_db.py` | Только disposable DB; записать markers/skip conditions. Основной интеграционный блок Д4 |
| ML reproduction | `scripts.verify_week16_backend` | Два training processes, synthetic reproducibility, не научная валидность Houston/EU; Д4/Д5 |
| Startup/restore | `scripts.bootstrap_demo --project ... --report ...`, W14 workflow/script | Новый project/ports/volumes, clean/repeat/persistence и отдельная пустая restore DB; Д4/Д5, не внутри Д1 |

Подготовка настоящего native (если требуется, вне основного Д1 timebox). Взять инструкции [cpp-router README](../../cpp-router/README.md), использовать Python того же locked env:

```powershell
$taskPython = uv run --frozen --no-sync python -c 'import sys; print(sys.executable)'
$taskPybind = uv run --frozen --no-sync python -m pybind11 --cmakedir
cmake -S cpp-router -B build/w17-router -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON "-DPython3_EXECUTABLE=$taskPython" "-Dpybind11_DIR=$taskPybind"
cmake --build build/w17-router --config Release --parallel
ctest --test-dir build/w17-router -C Release --output-on-failure
$env:PYTHONPATH = (Resolve-Path build/w17-router).Path
uv run --frozen --no-sync python -c "import freight_router_py as n; print(n.__file__); assert all(callable(getattr(n.RouterGraph,k,None)) for k in ['shortest_path_to_any','scenario_path'])"
uv run --frozen --no-sync python cpp-router/tests/pybind_import_check.py
uv run --frozen --no-sync python -m pytest backend/tests/test_native_routing_e2e.py backend/tests/test_scenarios_native.py etl/tests/test_eu_turn_endpoints.py -q -rs
```

Для multi-config generator заменить import path на `build/w17-router/Release`; Windows DLL search должен соответствовать компилятору. Проверить SHA-256 реально загруженного `.pyd/.so` и число CTest tests, не пустой pass. Build не запускает HTTP server, DB или model artifact автоматически.

Frontend baseline выполняет №2 на Node 24; №3 может повторить при проверке consumer/config интерфейса в чистой среде. [package.json](../../frontend/package.json) lint/typecheck — выборочные syntax checks, не полный type system:

```powershell
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run typecheck
$env:VITE_API_URL = 'http://localhost:8000/api/v1'
$env:VITE_API_MODE = 'api'
$env:VITE_MAP_MODE = 'api'
npm --prefix frontend run build
git diff --check
```

Это проверка текущего absolute config. Сборка с `/api/v1` и доказательство, что workspace/consumers работают, входят в будущий config consumer patch, не считаются успешными из-за одной сборки. Никаких `scripts.export_openapi` при планировании/непринятых drafts: он перезаписывает snapshot.

Для полной поздней регрессии — отдельный locked environment + disposable DB/native, `uv run --frozen --no-sync python -m pytest backend/tests etl/tests ml/tests database/tests -q -rs`, затем scripts W14/W16. В unit-only среде не запускать весь suite с личной DATABASE_URL: отдельные tests делают записи и миграции.

### 8.4 Freeze impact будущего выполнения

Точный scope определён [verify_backend_freeze.py:13](../../scripts/verify_backend_freeze.py#L13) и [verify_router_freeze.py:13](../../scripts/verify_router_freeze.py#L13), не только текущим списком files в JSON.

| Будущая правка | Backend inventory | Router inventory | DB freeze |
|---|---|---|---|
| Новый backend adapter/capability/schemas/main/settings | `backend/app/**` — да | schemas/routing/scenarios и ряд конкретных adapters — да; новый geocoder файл сам по себе вне router scope | Нет, если без migrations |
| Новые contracts/draft/examples/OpenAPI | весь `contracts/**` — да | snapshot и перечисленные routing contracts — да, новые draft paths обычно вне router списка | Нет |
| `etl/data_packs.py`, `etl/eu_routing.py`, provider loader | да | да | Нет |
| `routing.py`, `scenarios.py`, `scenario-workspace.js` | Python runtime да; frontend нет | все перечисленные — да | Нет |
| `compose.yml`, `pyproject.toml`, `uv.lock` | да | да | Нет |
| `Dockerfile.frontend`, новый nginx config, `build.mjs`, `.env.example` | Эти пути не входят в текущие scopes | Эти пути не входят в текущие scopes | Нет; всё равно требуют review и startup tests |
| Только этот план в `docs/planning/` | Нет | Нет | Нет |

После foundation runtime/drafts обычный W16 integrity checker ожидаемо обнаружит drift. Не удалять scopes, не отключать jobs, не recapture от dirty tree, не выдавать это за неожиданный баг. Д1 зафиксировать перечень затронутых files и baseline evidence; новый W17 inventory/reconciliation согласовать с владельцами после committed runtime и необходимых checks в последующие дни. Исторические timings/reproduction/DB freeze evidence не переписывать. Новый DB schema не требуется, migrations остаются без изменений.

## 9. Конфигурация/proxy и передача команде

### 9.1 Интерфейс Д1; реализация proxy Д3

Целевой browser API base: **`/api/v1` на том же origin, что frontend**. Явный absolute `http(s)` override оставить для отдельного dev/API запуска. Предлагаем общий helper №2: `normalizeApiBase(value, pageOrigin)` принимает только root-relative `/api/v1` либо explicit http(s) URL, удаляет trailing slash и не удваивает `/api/v1`; тестируемые inputs include relative/absolute/trailing slash/invalid scheme. Нельзя незаметно перенаправлять invalid config в старый cloud demo.

| Файл / владелец | Будущее изменение | Проверка после реализации |
|---|---|---|
| Новый `ops/nginx/frontend.conf` / №3 | `location /api/v1/` → `http://api:8000` с сохранением полного path/query; **без URI suffix**, который удалит `/api/v1`. Отдельно `/api/v1` exact и `/health/ready` | `/api/v1/data-packs`, search query UTF-8, JSON POST, errors/statuses, readiness same-origin |
| Тот же nginx / №3 | Forward Host/Origin/X-Request-ID/протокола; не переписывать browser Origin в allowed localhost; сохранять X-Scenario-Result-ID и Retry-After; bounded proxy timeout выше geocoder deadline (предложение 15 s) | Scenario success/unreachable headers, 403 чужого Origin, 429 retry, upstream down → честный gateway error |
| Тот же nginx / №3+№2 | API paths не попадут в HTML fallback; health/API responses no-store, static HTML/config короткий cache; assets отдельно | 404 API не превращается в index.html/200; повторный result GET без скрытого POST |
| `Dockerfile.frontend` / №3 | Copy custom nginx config, default build arg `/api/v1`; оставить JS MIME и healthcheck | nginx config syntax, clean image, frontend/api reverse route |
| `compose.yml` / №3 | Build arg `/api/v1`, backend Photon env, service DNS `api:8000`; API_PORT для host остаётся независимым | Смена FRONTEND_PORT не ломает routing; loopback bindings, TCP DB health, существующие volumes не трогать |
| `.env.example` / №3 | Описать server GEOCODING_* и frontend base override; не Photon URL в VITE, не секреты | Example соответствует реальному settings parser, личный `.env` не меняется |
| `frontend/scripts/build.mjs` / №2 | Удалить неявный cloud default, распространить base во все configs; согласовать runtime vs build-time policy | В dist нет случайного cloud URL, все consumers используют единый base |
| `scenario-workspace.js` и frontend API helper / №2 | Снять absolute-only restriction через общий normalizer; permalink URLs оставить отдельными | Относительный base + scenario CRUD/calculation/saved read + errors/headers/stale responses |
| README/config docs / №3 после live checks | Same-origin примеры и отдельный dev override | Второй участник повторяет documented startup на чистом checkout в Д5 |

Runtime config vs build-time config надо выбрать с №2. Минимальный недельный scope — существующие generated JSON с default `/api/v1` и explicit dev build override; серверные Photon настройки меняются без пересборки JS. Новый frontend runtime-config endpoint не является обязательным. Basemap provider/attribution задаёт №1, они не идут через API proxy и не должны ломаться при смене API origin.

Readiness path `/health/ready` остаётся вне `/api/v1`; предлагается отдельный nginx location, не перенос backend endpoint. Proxy настройки production TLS/auth не входят в локальный Д1. Сам proxy полностью последующие дни; в Д1 только документ, ownership и consumer interface.

### 9.2 Ответственность и зависимости

| Область | №1 | №2 | №3 | Когда / статус |
|---|---|---|---|---|
| Coverage | Владелец проверенных bbox/границ, источник/точность | Отображение и active pack state | Backend policy, отказ вне зоны | Вход нужен Д1, пока ожидается |
| Address pairs | **По две пары Houston и EU** (4 endpoints на территорию), lat/lon, source URL/date, labels, ожидаемая пригодность | Explicit candidate selection UX | Fixture normalization и live smoke/resolve проверка | До принятия thresholds, не заменять одними control IDs |
| Snap thresholds | Данные positive/negative near-boundary, distances/distribution, ограничения coverage | EU start/targets и UX объяснения | Предложение thresholds, inclusive rule, policy version | Совместное решение, пока draft |
| API contracts | Проверяет territory/provenance/analytics причины | Проверяет fields/errors/EU semantics/config compatibility | Автор draft/Pydantic/OpenAPI/examples после принятия | Draft №2 к T+180, подтверждение отдельно |
| Demo catalog | Проверяет учебные labels и маркировку | Показывает synthetic и выбор | Источник координат/IDs из snapshot, provider | Независимо от public network |
| Adapter/tests | Real source review при необходимости | Consumer fixtures/UI errors | Provider, config, cache/rate/timeout/offline tests | Foundation Д1, live integration Д2 |
| Frontend API base | Проверяет карту/атрибуцию и analytics consumers | Владелец build/client/absolute URL fix | Владелец nginx/Compose/env specification | Interface Д1, proxy Д3 |
| Native/scenario | Проверяет данные/coverage | Владелец native semantics и frontend lifecycle | Общая validation/orchestration/persistence | Общие проверки Д2–Д4 |
| DB/ML guards | Владелец schema/data, review | Сохраняет disabled UX | Не включает unsupported ML/DB MVP shortcut | Постоянный invariant |

**Самостоятельно №3:** baseline isolation/diagnostics, чтение current contracts, draft JSON/errors, adapter interface, DTO/typed errors, config specification, freeze impact и report.

**На fixtures без внешней зависимости:** Photon normalization/failures/cache/limiter/clock, dev-mini catalog, readiness permutations, EU state-set shape, in-bbox-but-far generated graph, stale identity responses, frontend mock handoff. Это не подтверждение реальных адресов, доступного public сервиса или успешной DB/native интеграции.

**Нужны данные/согласование:** реальные address pairs и coverage от №1, threshold policy, отказ 422 с per-endpoint details, new network release string vs старый scenario integer, graph race headers/body и base URL helper от №2. До решения не вводить несовместимую live API вариацию.

**Передать №2 до завершения backend:** оба успешных search fixtures, empty/429/503, capabilities partial/unsupported, resolve success/failure с A/Б и EU targets, lat/lon vs lon/lat, invalidation/swap rules, `/api/v1`, coverage/threshold draft status. Все эти материалы доступны уже из этого плана; при будущем исполнении вынести в именованные JSON files без ожидания геокодера.

### 9.3 Готовые тексты передачи (не отправлены)

**№1, запрос входных данных:**

> Готовлю backend W17 Д1: нужны проверенные coverage для Houston extract и EU corridor, по две реально проверяемые адресные пары в каждой территории. Для каждого endpoint: точный label/адрес открытого объекта, WGS84 lat/lon, source URL и дата проверки, ожидаемый physical/router endpoint если известен. Нужны также точки у границы и внутри bbox далеко от сети и snap distances для выбора per-pack threshold. Houston 500 m пока гипотеза; EU Duisburg control уже 508.337 m, поэтому общий 500 m непригоден. Подтверди distinction extract bbox / actual network и учебные названия dev-mini. До получения использую только явно помеченные fixtures; реальный address flow не объявляю проверенным.

**№2, ранний пакет к T+180:**

> В плане W17 №3 Д1 раздел 6 содержит draft capabilities/search/resolve JSON и HTTP errors. Координаты API `{lat,lon}`, GeoJSON `[lon,lat]`, все node/edge IDs strings. Candidate выбирается явно, изменение текста/pack снимает выбор и старый resolve; swap требует нового directed calculation. EU resolve возвращает один neutral origin и весь destination state set, включая neutral state; в действующий routes/compare отправляй coordinates, не первый target ID. Новый base `/api/v1`; текущий createScenarioWorkspace отклоняет relative URL, нужен общий normalizer и consumer tests. До backend можно использовать fixtures. Нужны решения по 422 per-endpoint response, string network ID нового API vs existing scenario integer, identity race precondition headers/body и policy thresholds с №1. Согласование пока не зафиксировано, proxy будет Д3.

**Общий handoff в конце Д1:**

> Приложить точный дневной SHA, branch и results по HTTP/unit/native/DB/CI отдельно, список skipped/timeouts и adapter fixtures. Отметить принятые решения с именем reviewer и время, остальные оставить pending с владельцем и следующим действием. На Д2: live search → resolve policy → capability readiness → повторная validation ordinary/scenario. Proxy/config runtime Д3. DB MVP routing_data_pack остаётся null, Houston/EU ML guards остаются. Запросы чужой личной БД и записи в исторический shared deployment не выполнялись.

## 10. Риски и действия при задержке

| Риск / триггер | Ограничение времени | Действие и честный результат |
|---|---|---|
| Locked install/download не завершился | Стартовые 10 мин | Сохранить error/versions, продолжить contracts offline; infrastructure setup в резерв/начало Д2, baseline «не завершён». Не релаксировать lock |
| HTTP test завис снова | 90 s attempt, максимум 20 мин исследования | Stack/isolated reproducer + открытый blocker; пройти независимые unit tests с явным scope. Не удалить regression и не написать API pass |
| Нет компилятора/native | До конца baseline окна определить gap | Fake adapter отмечен отдельно; build/native controls перенести на подготовленную среду Д2/Д4, не реконструировать путь Python |
| №1 не передал адреса/coverage | Контракты к T+180 всё равно | Передать placeholders/fixture scope №2, threshold unapproved; не подставлять downtown control IDs вместо адресных пар. Назначить вход на начало Д2 |
| №2 не ответил по contracts | К T+180 передать draft, к T+360 decision log | Доработать независимый adapter; не объявлять согласование. Live handler/schema wiring ждёт выбора несовместимых вариантов |
| Photon 429/offline | Один bounded smoke, никаких циклов публичных запросов | Offline fixtures + явный live unavailable; cache/limiter и coordinate path; self-host/provider change — отдельное решение, не public Nominatim fallback |
| Не укладывается foundation | T+300 stop | Минимум: protocol/normalizer/typed failures/config + tests. Production cache/limiter wiring и live handlers Д2 с записанной недоделкой; при неполном minimum Д1 не принят |
| Freeze drift после будущих runtime/draft files | Ожидаемо с первого scoped изменения | Записать diff и новый development cycle; не пересчитывать W16 inventories в Д1, не отключать gates. Reconciliation с владельцами Д4/Д5 |
| Git push недоступен | В финальном 15-минутном блоке | Сохранить локальный commit; при SSH failure попробовать разрешённый HTTPS без смены remote. Отдельно указать push blocked, не говорить «опубликовано» |
| Исчерпаны 360 мин | Жёсткий stop | Report: done/pending/blocker и точный перенос, без скрытого расширения бюджета. Weekly reserve расходуется только явно |

Приоритет сохранения в 6 ч: достоверный baseline status → draft contracts для №2 → normalizer/provider foundation → config/handoff. Не забирать часы у обязательных contracts ради полной Docker/native репетиции. Незапущенные gates остаются незапущенными.

## 11. День 2 и дальнейшие дни

Д2 по недельному бюджету 7 ч: 2 ч завершение geocoder/live handler; 2 ч resolver/snap validation; 1 ч capability readiness; 1 ч error/cache production wiring; 1 ч tests/integration. Входы — принятые draft decisions, №1 coverage/address fixtures, HTTP diagnostics status и основа adapter.

На Д2 перенести:

- Действующие три endpoints после согласования: models → examples/contracts → implementation → **затем** OpenAPI export с diff review и snapshot tests; не оставить fixtures как недоказанный production readiness.
- Общую endpoint policy для ordinary и scenario requests, per-pack thresholds, unknown pack vs not-loaded pack, stale identity preconditions и diagnostics coverage.
- Полный HTTP transport lifecycle/cache/rate/error wiring и один честный реальный address→candidate→resolve→C++ route на Houston; EU controls и state sets при наличии среды.
- Реальные две адресные пары для каждой территории, если не получены Д1. Без них новые thresholds не объявлять принятыми.
- Невыполненный baseline/native setup с явным перераспределением недельного резерва; не добавлять это молча поверх 7 ч Д2.

На Д3: nginx/Compose/same-origin consumers и проверка scenario boundary. На Д4: disposable DB/native/ML E2E, errors/races/regressions, inventory impact review. На Д5: clean/repeat/persistence, затронутая restore проверка, second-person startup и новый согласованный baseline. Ни proxy полностью, ни DB migrations, ни модель Houston/EU, ни release/tag не входят в Д1.

## 12. Чеклист приёмки будущего Дня 1

Ниже **пустые** пункты будущего выполнения. Наличие этого плана не означает их прохождение.

- [ ] Дневная ветка создана поверх опубликованного плана; ancestry проверена, SHA/versions зафиксированы.
- [ ] Чистая locked environment установлена без личного `.env`/DB; установка и actual package versions записаны.
- [ ] Проблемный HTTP nodeid завершён либо timeboxed timeout/error документирован; при timeout API validation gate остаётся открытым.
- [ ] Unit/contract/ETL/ML outcomes и пропуски перечислены; fake native отделён от настоящего binary/CTest/native controls.
- [ ] Актуальные PR/Issues/Actions проверены на точном SHA; отсутствие runs не названо green или работающим pending job.
- [ ] Три draft contracts имеют поля/types/nullability/limits, requests, success/empty/errors и пригодные для №2 JSON files.
- [ ] Capabilities различает routing/analytics/ML/scenario read/write/block/risk/geocoding и объясняет недоступность, без side effects.
- [ ] Resolve учитывает pack/graph/network/policy identity, distance и причину отказа; EU neutral origin и весь target set сохранены.
- [ ] №1 предоставил coverage + по две адресные пары Houston/EU и данные thresholds либо отсутствие оформлено как блокер приёмки policy.
- [ ] №2 получил draft пакет до окончания backend, дал решения по спорным полям/статусам/identity/API base либо pending явно записан.
- [ ] Adapter protocol/normalizer/typed errors/config и demo catalog проверены offline fixtures; public API не вызывается pytest.
- [ ] Cache/limiter/timeout seams проверены fake clock/transport; production недоделки отдельно, 429/503 не превращаются в empty 200.
- [ ] Photon условия и атрибуция сверены, moderate-demo usage отмечено, public Nominatim автоматически не подключён.
- [ ] Config interface `/api/v1`, absolute dev override, absolute-only consumer fix и nginx change list переданы, proxy реализация оставлена Д3.
- [ ] C++ search, ID precision, route result shape, immutable scenarios и guards DB MVP/Houston/EU сохранены.
- [ ] Runtime scope/freeze impact зафиксирован; W16 evidence не переписано, schema/volumes/личные БД и `.env` не изменены.
- [ ] Day1 report содержит только фактические outcomes, конкретные Д2 carryovers и сверку **360 минут**.
- [ ] Conventional Commit и push дневной ветки выполнены; постоянная ветка общего draft PR продвинута fast-forward к завершённому этапу. PR остаётся draft до выполнения всего плана.

## 13. Первые действия при начале выполнения

1. Прочитать последние решения в этом документе, проверить remote integration commit и чистое дерево; создать `codex/week17-participant3-day1-foundation` из актуальной вершины `codex/week17-participant3`, а не из main или старого plan commit.
2. Запустить locked setup и subprocess HTTP reproducer по §8, уложиться в baseline 60 мин; записать facts, не переносить старые pass counts.
3. В командном процессе передать №1 запрос coverage/address pairs и №2 draft package §6/§9; продолжить provider foundation на fixtures, пока ждём конкретных решений.

При подготовке этого документа сообщения участникам не отправлялись; тогда к публикации относился только файл плана. Текущие результаты последующего выполнения см. в [отчёте Дня 1](week-17-participant3-day1-report.md); согласование участниками не подменяется наличием опубликованных draft files.
