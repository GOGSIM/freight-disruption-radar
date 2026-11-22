# Week 15 — участник №2: документация, Scenario UX и репетиция

Дата исходного плана: 16 ноября 2026, Europe/Moscow. Реализация начата 18 ноября;
актуальные уточнения и аудит A реализации приведены в разделе 14.
Ветка документа: `konash/plan-week-15-participant-2`, отдельно от W14, от main
`bf2378c602c6ec1fea4827a89ec1e8815440aa93`.
Будущая ветка реализации: `konash/week-15-participant-2-documentation-rehearsal`.
Её создать от заново проверенного main, предпочтительно после включения W14,
а не от старого worktree. Если #56 ещё открыт, действует отдельный порядок ниже.

## 1. Основание и обязательная матрица методички

Источник — [README](../../README.md), раздел «Week 15 — Documentation, clean clone,
rehearsal», №2; правила — [CONTRIBUTING](../../CONTRIBUTING.md).
Ориентир №2 — 10 часов. Ожидание чужого bootstrap/данных и установка toolchain
учитываются отдельно; это оценка работы, не обещание даты готовности команды.

| Пункт методички | Что именно сделаю | Обязательное доказательство |
|---|---|---|
| C++ architecture docs | Карта модулей, владение графом и overlays, загрузка snapshot, границы pybind/API/UI | Документ со ссылками на текущие файлы/символы, диаграммы, проверенные примеры сборки и импорта |
| Algorithm explanation | Dijkstra, A*, risk-aware objective, target sets, reconstruction, статусы и численная устойчивость | Формулы и псевдокод совпадают с реализацией; примеры и ссылки на независимые W14 regressions |
| Benchmark tables | Проверенные таблицы median/P95, expanded nodes, scoped memory; происхождение каждого числа | Raw samples, identities/build/OS, оба порядка запуска, независимый пересчёт; исторические и новые результаты разделены |
| Scenario UX polish | Понятные состояния, метрики, действия и доступность существующего Scenario Workspace | Точечный diff, Node regressions и браузерная проверка с настоящим API/native/DB |
| Общий DoD | Участие №2 в clean-clone запуске по README и демонстрации routing/scenario | Свежая папка, заново установленные зависимости/сборка, реальные маршруты и saved scenario, журнал команд и ожидаемых результатов |

Не подменять общий DoD открытием статического mock/preview или запуском из
старой папки с личными DLL, `.venv`, `node_modules`, `.env` и готовой БД.
Точная формулировка общего DoD в методичке:

> Новая машина/чистая папка поднимает проект по README без личных «магических» шагов.

## 2. Проверка A до составления плана

Снимок получен 16 ноября 2026, 21:03 MSK; main и heads получены без prune.

| Объект | Проверенная версия | Результат |
|---|---|---|
| main | `bf2378c602c6ec1fea4827a89ec1e8815440aa93` | База плана; включает #53 |
| Единственный открытый PR #56, наш W14 | `fd3f4da4ec1cf07d6e00dc905e83172ed963c82c` | main↔#56 merge-tree чистый |
| Другие открытые PR участников | Нет на момент проверки | Закрытые remote heads не получались |
| План ↔ main / #56 | Пока документ не добавлен | Парные и общее деревья чистые |
| Будущие W15 docs/Scenario paths ↔ #56 | Пересечений фактических файлов нет | Это предварительная оценка, не гарантия будущего diff |

Общее начальное дерево main+#56: `4f521f018910a2901bbd471f3fa62677cb5edb24`.
README blob: `1c2adbebca0f1cb7888a50f74fe3dcd58a5f90f0`.
W14 ещё открыт: его зелёный CI и исправленные замечания не означают merge в main.
Повторная проверка B обязательна после подготовки документа и перед реализацией.

## 3. Границы ответственности и условия старта реализации

- №2: C++/routing docs, объяснение алгоритмов, routing benchmark tables,
  Scenario Workspace polish и routing-часть репетиции.
- №1: final ER, data dictionary, SQL/DB performance appendices и общий UI polish.
  Не менять его DB-документы, схему, индексы, общий дизайн карты/дашборда.
- №3: OpenAPI, model card, ETL docs, `scripts/bootstrap_demo.py`, demo snapshot,
  orchestration clean-clone rehearsal. Не создавать второй общий bootstrap.
- Shared frontend foundation требует review №1/№2; API/bootstrap изменения —
  согласованного review с №3. Сначала сделать конкретный проверяемый diff.
- Сохранять W12 feature freeze: без нового routing API/алгоритма, registry/SHAP UI,
  EU ML, динамической перестройки графа, production default switch и нового trainer.
- W16 router freeze, release tag и финальный командный benchmark не объявлять
  выполненными работой W15. В W15 готовится документация и репетиция.

Перед кодом проверить фактический статус #56. После merge его обязательные W14
tests/CSV geometry oracle и оба workflows должны сохраниться. Если он ещё открыт,
не переносить его коммиты в W15: после отдельного задания на реализацию вести
независимые docs/Scenario UX от текущего main и проверять временный общий stack.
W14 suites тогда запускать в этом stack и явно указывать контекст; не выдавать
его за main. Финальную командную репетицию повторить на принятой общей базе.
Новые замечания W14 исправлять в W14, а не прятать в W15.

Для реализации создать отдельный W15 №2 Issue с матрицей выше; номер пока не
назначен. Сохранить пользовательский checkout. Новая ветка — от актуального main
с `--no-track`, без force push и без веток других участников в её истории.

### Найденные особенности текущего проекта

1. Production physical routing в `RouterRegistry.shortest_path` вызывает
   `shortest_path[_to_any]`; результаты A* benchmark сами по себе default не меняют.
2. `Graph` строится через mutators, но поиск получает const graph; архитектура
   не должна выдавать mutable C++ тип за автоматически неизменяемый объект.
3. Frontend — статические ES modules. `npm run dev` сейчас печатает заглушку,
   поэтому не документировать его как работающий Vite/React server.
4. `scripts/bootstrap_demo.py` сейчас только печатает Week 0 expected fixture.
   Его наличие не доказывает полноценный bootstrap; расширение — задача №3.
5. W14 #56 — самостоятельный routing restore gate. #55 закрыт merge в старую
   base branch #52; не предполагать, что его отдельный restore job есть в main.
6. EU release материализуется из закреплённого normalized archive, но первая
   установка пакетов/образов/Catch2 требует сети. «Offline graph» не равно
   «полностью offline installation».
7. Настоящие Houston held-out features/matching artifact, final lineage и научная
   ML-приёмка остаются отдельными условиями W12; W15 их не закрывает текстом.

## 4. Файлы и предотвращение пересечений

| Путь | Действие в будущей реализации | Граница |
|---|---|---|
| `docs/routing/cpp-architecture.md` | Новый основной документ архитектуры | №2 |
| `docs/routing/algorithms.md` | Новый документ алгоритмов и контрактов | №2 |
| `docs/benchmarks/week-15-router.md` | Итоговые таблицы, методика, limits, ссылки на raw | №2; W13 evidence не переписывать |
| `docs/benchmarks/results/week15-*.json` | Только проверенные нормализованные измерения | Без binaries/raw graphs/models/secrets |
| `docs/routing/scenario-rehearsal.md` | Короткая проверяемая routing/Scenario инструкция | Дополняет README/№3 bootstrap |
| `cpp-router/README.md` | Краткий индекс и минимальный build example | Не дублировать полные документы |
| `docs/planning/week-15-participant-2-report.md` | Матрица фактической приёмки и handoff | Явные pass/skip/open gates |
| `frontend/src/features/scenarios/workspace.html` | Локальные подписи, справка, доступность, CSS | Не общий theme/map redesign |
| `frontend/src/features/scenarios/scenario-workspace-page.js` | Presentation/render/focus polish | State/API semantics сохраняются |
| `frontend/src/features/scenarios/scenario-workspace.js` | Только подтверждённый UX/state bug с regression | Не менять endpoint/payload/identity |
| `frontend/tests/scenario-workspace[-page].test.mjs` | Значимые interaction regressions | Не ослаблять W14 checks |
| `README.md` | Минимальные ссылки и проверенный routing startup | Shared file; править существующий раздел, не общий EOF |

По умолчанию не менять C++ kernel, CMake, bindings, OpenAPI, DDL/migrations,
ML, lockfiles, Compose/Dockerfiles и `scripts/bootstrap_demo.py`. Если выявится
реальная ошибка запуска — воспроизвести, определить владельца, исправить минимально
в соответствующем scope и повторить затронутые проверки. Сам план меняет один
новый Markdown-файл; этот список не означает разрешение на произвольный refactor.

## 5. Этап A — preflight и фиксация базы, 0,75 ч

1. Повторить inventory main/open PR, сохранить точные SHA, base/target каждого PR,
   changed paths, unresolved comments и CI. Не использовать старые search results.
2. Прочитать README W15 №2/DoD, W12 freeze, CONTRIBUTING и новые AGENTS.md, если есть.
3. Составить coverage inventory existing docs/tests: reuse вместо копий.
4. Зафиксировать Python 3.11–3.13, Node 24, CMake ≥3.25, C++20 compiler/generator,
   pybind/NumPy и фактический native output path. После ошибки команды остановиться.
5. Различать три режима: полный Compose; native/core developer run; static preview.
   Для manual run без Docker нужна отдельно установленная/доступная PostGIS.
6. Открыть W15 №2 Issue и новую ветку после проверки базы и статуса W14.

Выход: актуальная SHA-таблица, readiness checklist, перечень реальных пробелов.

## 6. Этап B — C++ architecture docs, 1,25 ч

Читать [Graph](../../cpp-router/include/freight_router/graph.hpp),
`graph.cpp`, `graph_snapshot.hpp`, `graph_loader.{hpp,cpp}`, `types.hpp`,
`risk_field`, `scenario_overlay`, `risk_diagnostics`, `routing.hpp`,
[binding](../../cpp-router/bindings/pybind_module.cpp),
[Python adapter](../../backend/app/routing.py) и `route_diagnostics.py`.

Документировать с проверяемыми ссылками на символы:

1. Поток snapshot/manifest → validation → owned native arrays/Graph → const search
   + request overlays → RouteResult/trace → Python geometry/REST → Scenario UI.
   Две небольшие Mermaid-схемы: компоненты и один paired scenario request.
2. `NodeId/EdgeId` — signed int64, sparse/negative/0 допустимы; это не array index.
   REST IDs остаются каноническими строками без потери precision в JavaScript.
3. Реальное adjacency representation: unordered node/edge indexes и per-node
   vectors outgoing edges, сортируемые по EdgeId; reserve/build phase отдельно.
   Не описывать CSR/contiguous adjacency, которых в реализации нет.
4. GraphMetadata: data_pack/graph_version/network_release. Граф source-neutral;
   NOAA/FEMA/Eurostat/ETL/ML остаются за границей C++ search.
5. RiskField и ScenarioOverlay владеют request data; overlay связан с graph
   instance, graph должен пережить overlay. Определить ответственность C++ caller
   за отсутствие мутаций во время поиска; pybind не выдаёт runtime mutators.
6. Binding validation/copy перед GIL release, ownership/lifetime NumPy inputs,
   scalar/target-set methods и alias `scenario_path == scenario_overlay_path`.
7. Native не содержит PostGIS, HTTP, model training и GeoJSON reconstruction.
   Directed line строит Python adapter; zero route имеет geometry=null.
8. Build targets `freight_router_core`, `freight_router_py`, Catch2 и benchmark;
   optional module/load errors не должны превращаться в ложную готовность API.

Выход: архитектурный документ + краткий cpp-router index. Каждый пример использует
публичную существующую сигнатуру и запускается с свежим module, а не старым PYD/SO.

## 7. Этап C — объяснение алгоритмов, 1,25 ч

Основа — [единый kernel](../../cpp-router/src/dijkstra.cpp), `graph.cpp`,
`edge_cost.hpp` и contracts `route-result-v2`, `risk-overlay-v1`, `graph-loader-v0`,
`scenario-routing-v1`, `route-risk-diagnostics-v1`. Контракты не переписывать.

- Dijkstra: frontier tuple, relaxation, stale entries, predecessors, stopping
  condition и восстановление направленных NodeId/EdgeId. Псевдокод соответствует
  одному kernel, не изображает три независимые реализации.
- A*: physical objective тот же. `h(v)=scale*min(Haversine(v,t), t∈targets)`;
  scale из graph construction ограничен допустимыми edge-length ratios и 1.
  Ребро без координат endpoint обнуляет graph scale; для совпадающих позиций
  отношение length/Haversine не вычисляется. Removal blocked
  edges не делает lower bound недопустимым. Не обещать speedup/меньше expanded
  на каждом графе и не подменять scaled heuristic обычным Haversine.
- Risk-aware search использует `Σ d_e*(1+λ*r_e)` с λ finite ≥0, h=0. Отдельного
  risk-aware A* в коде нет. `distance_m=Σd_e` — физическая длина, а не objective.
- Effective risk: blocked исключается; manual override, включая 0, затем model,
  затем base. Empty/inherit и 0 различаются. Partial prediction не означает 0.
- `weighted_risk=Σ(d_e*r_e)/Σd_e`, `max_edge_risk=max(r_e)`; объяснить scaled
  accumulation для subnormal distances и защиту finite/overflow. Native risk
  float32, REST aggregates округлены до 6 знаков; frontend tolerance сохраняется.
- Target sets: один search к любому допустимому arrival state. EU origin neutral,
  destination — все arrival states физического узла; derived IDs не OSM node IDs.
  Static turn restrictions компилирует producer, C++ не читает OSM relations.
- Статусы invalid_source/invalid_target/unreachable/ok, empty/mixed target sets,
  same-node zero, directed reverse independence и equal-optimum ties. Validate
  overlays/lambda/IDs даже для zero path согласно фактическому порядку вызовов.
- Сложность выводить для фактических heap/maps и k=число targets; учитывать
  O(k) heuristic evaluation и duplicate heap entries. Hash access описывать
  с допущениями, не выдавать textbook bound за безусловную worst-case гарантию.
- Привязать каждый инвариант к existing Catch2/target-set/overlay/numeric tests
  и независимому W14 Floyd–Warshall/CSV oracle после merge #56.

Дать один небольшой directed example shortest/risk-aware/block с ручным расчётом
objective и risk, совпадающим с committed fixture; не называть fixture risk
предсказанной вероятностью происшествия или доказательством безопасности.

## 8. Этап D — Scenario UX polish, 2 ч

Сначала пройти настоящий `scenario-workspace.html`; составить короткий before/after
список наблюдаемых неудобств. Ниже — acceptance targets, а не заявление, что все
эти defects уже обнаружены. Править только подтверждённые пробелы presentation.

| Flow | Что проверить/улучшить | Что обязательно сохранить |
|---|---|---|
| Baseline load/retry | Понятный progress, API failure и поле для исправления | Старые geometry/context не восстанавливаются поздним response |
| Edge edit | Exact directed ID, blocked/manual/inherit, объяснение пустого ввода | Signed IDs, explicit 0, reverse edge независим; EU transition ≠ физическая дорога |
| Save copy → compute | Различимые фазы, отсутствие double submit, понятный immutable UUID | POST не повторяется автоматически после network failure; saved copy без result не объявляется рассчитанной |
| Success | Читаемые distance units и risk scores, baseline/scenario/variant labels | Не смешивать model/manual/base и не превращать risk score в денежный ущерб |
| Zero / unreachable / unavailable | Отдельные понятные состояния и допустимые действия | Zero geometry=null; при unreachable baseline и его trace остаются selectable; unavailable не становится 0 |
| Reset / context change | Предсказуемый возврат focus/selection | Cancel/token guards, result ID/trace reset, no stale async/map response |
| Saved scenario | Показ scenario/result identity, нормальная ошибка UUID/context | Read не повторяет inference; editing создаёт новый scenario ID |
| Keyboard/mobile | Native buttons, labels/help, aria-live/busy, focus-visible, table scroll | ordinal occurrence selection, доступные IDs без truncation и работоспособная карта |

Приоритет: понятные phase/error/action тексты, единицы/формат метрик, keyboard
focus и scoped responsive layout на 320/768/1280 px. Сохранять raw values и API
payload; форматирование только presentation, без округления request probabilities.
Не заменять английский UI глобальным переводом в рамках этой задачи.

Использовать существующий controller как единственный state source. Сохранить
MapLibre source-existence gate после setData: `isStyleLoaded()` не служит запретом
обновлять уже существующие sources. Не строить 160k DOM options для EU.

Диагностика должна честно сообщать incomplete lineage / explanation unavailable
для данного расчёта. Наличие отдельного explanation endpoint не разрешает
привязывать чужой batch/model/edge или рисовать synthetic SHAP как actual output.
Общий Risk Factors UI принадлежит №1; новую integration feature здесь не вводить.

Проверки — existing page/controller/diagnostic suites, только необходимые новые
interaction cases и браузер с настоящим API/native/DB. VM/HTTP/storage doubles
не считать браузерной или persisted DB приёмкой. При найденном production bug:
сначала regression, затем минимальный fix, повтор affected checks.
До этапа E пройти targeted correctness и frontend build/tests; broken build
не использовать для measurements. Финальный полный прогон остаётся в этапе G.

## 9. Этап E — benchmark tables, 1,75 ч

Переиспользовать [W13 methodology](../benchmarks/week-13-router.md),
`scripts/benchmark_router.py`, `backend/tests/test_week13_benchmark.py`,
`docs/benchmarks/cases/dev-mini.json` и pinned EU control-routes/release.

1. До fresh measurements закончить runtime/UX changes, сделать измеряемый commit
   с clean tracked tree. Raw выводить в ignored build; не менять код во время runs.
2. Свежий optimized native: actual Release/RelWithDebInfo/MinSizeRel и NDEBUG
   проверяет driver. Зафиксировать compiler/OS/Python, flags, imported module path,
   binary/driver/manifest/nodes/edges/cases/turn-states SHA, graph/release identity.
3. Dev-mini — sanity control; основной набор — полный pinned EU v2,
   148844 states / 162787 directed transitions, шесть направлений control routes.
   Не подменять его 25-node sample; точные числа заново сверить с release metadata.
4. По 30 samples после 3 warmups, обе очередности dijkstra-first/astar-first.
   Последовательные изолированные workers; без параллельных tests/build/train.
5. Проверять status, physical optimum, legal directed chain и выбранные metrics
   вне timing. Equal optima не требуют одного edge list между алгоритмами.
6. Таблицы: case/direction, graph identity/size, algorithm/build, median/P95 ms,
   expanded nodes, timing scope; отдельная memory таблица с OS/metric/phases.
   P95 — nearest rank ceil(0.95*n), не interpolation. Пересчитать по raw samples.
7. Timing = pybind call + native search + conversion; parsing/IO/validation вне.
   Process peak включает Python/NumPy/CSV/audit/native/results; high-water delta
   не live allocation и не чистая память adjacency. Не сравнивать разные OS как
   один baseline и не называть A* памятью в 790 MiB.
8. Before=Dijkstra, after=A* — сравнение стратегий на одинаковых inputs, не
   code-revision optimization. Ноль delta peak не доказывает memory improvement.
   W15 не переписывает adjacency из-за нового случайного timing результата.
9. Исторические W13 JSON не редактировать. W15 evidence имеет собственные файлы,
   measured commit/date и ограничения. Если используем старую таблицу — явно
   назвать её исторической, а не выдать за новый прогон.
10. Measurement commit и последующий commit с raw/docs различаются: записать оба
    назначения. После code/native/config/input/driver изменения measurements
    повторить; docs-only финальный commit не фальсифицирует measured revision.

Пример будущего запуска из корня после verified build; `native-dir` заменить на
фактический каталог module, включая Release у multi-config generator:

```text
uv run python -m scripts.materialize_eu_graph --output build/week15/eu-full
uv run python -m scripts.benchmark_router --native-dir build/week15/native --manifest build/week15/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order dijkstra-first --output build/week15/eu-dijkstra-first.json
uv run python -m scripts.benchmark_router --native-dir build/week15/native --manifest build/week15/eu-full/manifest.yaml --cases data/packs/eu-nl-de-be-2024/routing/control-routes.json --iterations 30 --warmup 3 --order astar-first --output build/week15/eu-astar-first.json
```

Smoke mode — только correctness в CI, не источник performance numbers. Если
нет verified optimized build/памяти/ресурса для полного графа, gate остаётся
открытым; не заменять цифры выдуманными, smoke или чужой машиной без маркировки.

## 10. Этап F — clean clone и совместная репетиция, 1,75 ч

### Общая обязательная дорожка

1. Зафиксировать с №3 accepted startup/snapshot/version и с №1 dataset/DB readiness.
   Действующий README Compose — самостоятельная full-stack дорожка: рабочая
   репетиция не должна без причины ждать нового bootstrap script. Если №3 меняет
   CLI, использовать только принятый интерфейс; Week 0 printer им не является.
2. После публикации W15 clone именно проверяемого remote commit в новую папку,
   без копирования build, venv, node_modules, artifacts и пользовательского .env.
   Worktree с переиспользованным cache не является единственным clean-clone proof.
3. Записать OS/tool versions, commit, команды, expected/actual output. Базовый
   поддерживаемый full-stack путь — Docker/Compose из README; dev alternatives
   отмечать отдельно. В этой задаче не устанавливать Docker без необходимости.
4. Проверить свободные порты; использовать отдельный disposable Compose project
   `freight-w15-p2-rehearsal`. Не останавливать чужие сервисы и не удалять volumes.
   Если нужны другие ports — одновременно согласовать API/frontend/Origins и
   smoke URLs; не запускать hardcoded-port verifier против чужого приложения.
5. Выполнить ровно опубликованные README/№3 команды. Readiness, API version,
   native capability и фактический graph/model artifact должны проверяться.
6. Из свежего браузера пройти baseline → block/manual → compute → saved reload
   → reset. Проверить реальные POST/GET, UUID и graph/batch identity, отсутствие
   fallback на mock и повторного inference при чтении saved result.
7. Повторить bootstrap/restart на своём volume по принятому №3 протоколу:
   idempotency и сохранённый результат. Это отдельная проверка, не clean restore.
   W14 dump/restore gate сохранить; не запускать его очистку на пользовательской БД.
8. Повторить routing часть со вторым исполнителем по одной инструкции без устных
   личных шагов, если доступен. Его отсутствие не заменять заявлением о внешней
   проверке; fresh CI environment остаётся воспроизводимым доказательством.

### Минимальный набор демонстрационных проверок №2

| Проверка | Ожидаемое наблюдение |
|---|---|
| dev-mini forward/reverse | Directed shortest из committed control; reverse IDs самостоятельны |
| dev-mini verified ML | Настоящий synthetic artifact, nested risk_context, shortest/safest и default λ=2; λ=0 не теряется |
| Block / manual 0 / no-exit | Ожидаемый обход, явный 0, scenario unreachable при сохранённом baseline |
| Zero route | Нулевая дистанция, пустые edges/trace, geometry=null, без выдуманной точки |
| Reload immutable result | Тот же scenario/result и graph/batch, без нового inference |
| Real Houston road control | Expected OSM route; не объявлять это final Houston ML acceptance |
| EU | Correct coordinate presets/turn-state targets; shortest/block-only, без US overlays и EU ML |
| Error/context drift | 404/409/422/503/network различаются; старые shapes/result IDs очищаются |

### Developer/без-Docker инструкция

Разделить внешнюю PostGIS, API/native и статический frontend. Проверить наличие
uv перед `uv sync --all-extras`; при отсутствии остановиться и дать проверенный
способ подготовки environment, а не выполнять следующие команды с пустыми vars.
Не печатать credentials. Не публиковать непроверенный `pip install -e` fallback.

Для native выбрать установленный C++20 compiler и generator; не default NMake
при отсутствии nmake. Python executable и pybind CMake dir брать из одного env.
Для Windows multi-config проверить Release subdirectory и runtime DLL resolution;
не коммитить пути Codex cache, C:\Temp или конкретного пользователя как prerequisite.
MSVC-specific инструкции не объявлять протестированными, если доступен только GCC.

Frontend: `npm ci` → production build с API/map mode=api и правильным API URL →
статический HTTP server для dist. Не `file://`, не dev-placeholder, не default mock.
API должен разрешать выбранный local Origin для scenario writes. Без PostGIS
получится только ограниченный native/read-only/preview режим; общий DoD не закрыт.

## 11. Этап G — проверки, CI, финальный аудит, 1,25 ч

1. Вначале проверить docs/source/links, примеры и независимый пересчёт tables.
   Не писать тесты, проверяющие только формулировки или копирующие implementation.
2. После UX changes: meaningful page/controller regressions, полный frontend
   build/typecheck/lint/test и браузерные flows из этапа D с реальными API/DB/native.
3. Fresh native build и непустой CTest discovery; полный CTest без фильтра.
   В PYTHONPATH — реальный новый module; явно проверить module.__file__/capabilities.
4. Запустить native/API/scenario/W12/W13 suites. После merge W14 — её checkpoint
   и geometry tests (CSV oracle не ослаблять), полный pytest с доступными deps;
   DB skips записать отдельно, CI DB/Compose/restore gates обязательны.

```text
cmake --build build/week15/native --config Release --parallel
ctest --test-dir build/week15/native -C Release --show-only=json-v1
ctest --test-dir build/week15/native -C Release --output-on-failure
uv run python -m pytest backend/tests/test_scenario_overlay_boundary.py backend/tests/test_scenario_workspace_integration.py backend/tests/test_week12_risk_diagnostics.py backend/tests/test_week12_scenario_ml.py backend/tests/test_week13_benchmark.py -q
uv run python -m pytest backend/tests/test_week14_routing_checkpoint.py backend/tests/test_week14_routing_geometry.py -q
```

Configure до этих команд: BUILD_TESTING=ON, Python module=ON, Release для
single-config; Python3_EXECUTABLE/pybind11_DIR из выбранного env. Сначала uv/deps
и compiler preflight. W14 filenames должны существовать в принятой базе.

```text
cd frontend
npm ci
node --check src/features/scenarios/scenario-workspace.js
node --check src/features/scenarios/scenario-workspace-page.js
npm run build
npm run typecheck
npm run lint
npm test
```

Каждая ошибка останавливает зависимые шаги: Bash set -euo pipefail, PowerShell
проверяет LASTEXITCODE. Native importorskip, пустой discovery и BUILD_TESTING=OFF
не считаются приёмкой. Не вводить latency/RSS SLA thresholds в GitHub.

Сохранить все существующие jobs и W12/W13/W14 required steps; новые проверки
добавлять в подходящие gates, не переписывать общий workflow ради green status.
Новый clean-clone job, если нужен команде, согласовать с №3 и reuse Compose,
не создавать конкурирующие scripts/CI orchestration.

## 12. Два аудита совместимости и обновления heads

**A — до плана/изменений.** Выполнен в разделе 2. Перед реализацией выполнить
снова, поскольку состояние репозитория меняется независимо от этого документа.

**B — после законченного плана, а при реализации перед финальным push.**

1. Заново получить inventory открытых PR, затем fetch только main и текущих heads.
   Не fetch/prune закрытые/удалённые ветки, не менять чужие branches/main.
2. Проверить фактические base/target: merged в старую base branch не означает
   попадания в main; squash может оставить add/add conflict у stacked PR.
3. Выполнить обычный трёхсторонний merge-tree кандидат↔main, кандидат↔каждый PR
   и последовательное общее дерево с реальными parents. Проверить обе стороны
   shared file changes; не ограничиваться GitHub mergeable или changed paths.
4. В общем дереве сохранить CMake tests, workflows, API schemas, source/graph/model
   identity и UI build paths. Текстовая чистота не доказывает semantic compatibility.
5. Для текущего документа проверить Markdown/локальные links, только один changed
   docs path и отсутствие runtime diff. Runtime tests ради планового Markdown
   повторно не запускать и не выдавать прошлые pass counts за новые.
6. Для будущего implementation tree проверить impacted suites, browser flows и
   dependency contracts. При изменении runtime heads — исследовать delta и повторить
   affected checks; при kernel/config/inputs — также native и performance evidence.
7. На окончательном опубликованном code head дождаться всех CI jobs. Исправить
   failures по logs, без отключения gates. Ещё раз проверить main/open heads;
   обновления после audit требуют новой проверки, не бессрочного «conflicts: none».
8. Подтверждённые чужие defects комментировать по конкретному SHA/diff line,
   не дублировать прежние исправленные замечания и не подмешивать peer commits.

### Итог аудита B данного документа

Повторная проверка выполнена 16 ноября 2026, 21:10 MSK; после внесения этой
записи проверяется также окончательная staged-версия документа.

| Проверка B | Результат |
|---|---|
| Inventory повторно | Единственный открытый PR — наш #56; других PR участников нет |
| Повторный fetch main/head | main `bf2378c602c6ec1fea4827a89ec1e8815440aa93`, #56 `fd3f4da4ec1cf07d6e00dc905e83172ed963c82c`; версии не изменились |
| Методичка повторно | README blob тот же; все четыре пункта №2 и точный общий DoD покрыты матрицей и этапами |
| Обычный merge-tree план↔main / план↔#56 | Оба без content conflicts |
| Последовательное общее дерево | Без конфликтов; реальные parents, без переноса peer commits в ветку плана |
| Текущий документ и будущие основные paths ↔ #56 | Файловых пересечений нет; для будущего фактического diff требуется новый аудит |
| Runtime/CI сохранность | В общем дереве C++/frontend/backend/contracts/workflows совпадают с #56; план добавляет только этот Markdown |
| Ссылки и scope | Локальные links проверены; №1/№3 scope не реализуется, код/данные/CI не менялись |

Это доказательство совместимости текущего документа на указанных heads, а не
предварительная приёмка ещё не написанного W15 кода. Воспроизводимые результаты
обоих этапов сохранены локально в ignored `build/plan-audits/` ветки плана.

## 13. Артефакты, handoff и условие завершения

Итог реализации: 4 пункта №2 из раздела 1, проверенные build/demo инструкции,
raw-backed benchmark tables, маленький UX diff и отчёт. В отчёте указать actual
commit/native/inputs identities, команды, tests/pass/skip, browser/environment,
clean-clone provenance, обе SHA-матрицы аудита и CI/evidence URLs.

Незакрытые shared gates имеют владельца и конкретный недостающий ресурс:
bootstrap/snapshot №3, DB/data readiness №1, W14 merge/review, реальные ML данные
отдельного W12 acceptance. Свои доступные документы/tests завершать независимо;
общий DoD не помечать завершённым, пока fresh startup/rehearsal реально не выполнены.

Последовательность A→B→C→D→E→F→G; после замечаний возвращаться к затронутому этапу.
Runtime changes завершить до fresh measurements. Затем readonly evidence review,
аудит B, отдельный W15 №2 PR, required reviews и exact-head CI. Исходный W14 PR
с новыми правками не использовать как ветку W15.

Разделы 2 и 12 сохраняют исторический аудит документа 16 ноября. Они не заменяют
аудиты фактической реализации из отчёта W15.

## 14. Повторный анализ перед реализацией — 18 ноября 2026

Issue [#60](https://github.com/GOGSIM/freight-disruption-radar/issues/60).
Свежая независимая ветка `konash/week-15-participant-2-documentation-rehearsal`
создана от main `124cc7443d22cdcff2737bf78d61e076d92f6eb7`; чужие коммиты не включаются.
W14 #56/#57 уже в main, оба обязательных restore workflows и CSV oracle сохранены.

Открыты #58 `788a1ae8d4b373f94bb83d94787dc614874d7dd1` и #59
`49861be323e753f60d867133a4f2bfaf7e23f515`. Main↔каждый PR и #58↔#59
объединяются без конфликтов. #58 меняет map.html/DB docs, #59 — bootstrap/API/ETL
docs; наши Scenario paths и routing docs отдельны. README правится в существующем
разделе архитектуры, не у общего EOF. Итоговый фактический diff проверяется заново.

Уточнения, предотвращающие ошибки плана:

1. Workspace URL хранит scenario ID и request, затем делает новый расчёт. Это
   существующее поведение; W15 не добавляет новый saved-result navigation API.
   Неизменяемость и отсутствие inference при чтении проверяются отдельным GET
   `/scenarios/{id}/results/{result_id}` и W14 restore gate. Нельзя называть
   перезагрузку Workspace чтением того же result UUID без нового вычисления.
2. Diagnostics shortest trace считает objective с lambda=0; safest — с requested
   lambda. Общая подпись таблицы должна это объяснять, а не приписывать lambda
   safest физическому shortest.
3. #59 вводит startup, но release asset `w15-demo-snapshot-v1` пока возвращает
   404 в подключённом GitHub API. Это shared gate №3, замечание оставляется в #59.
   Наш routing rehearsal использует существующий README Compose независимо от
   неопубликованных EU analytics bytes и не объявляет полную EU W15 приёмку.
4. Локально Docker/PostGIS отсутствуют. Real Chromium/API/native/DB rehearsal
   добавить в существующий consumer-owned `week14-routing` job: fresh checkout,
   сборка frontend/Compose, реальные HTTP и опубликованные screenshot/JSON.
   Не создавать второй bootstrap; W14 capture/empty restore/CSV/UI checks остаются.
5. Локальная GCC/Windows сборка требует правильно разрешённых Python import
   library и DLL. Такие настройки записываются как среда evidence, не как личные
   Codex paths в пользовательских startup prerequisites. MSVC не объявляется
   протестированным. Локальный reuse dependencies не считается clean clone.
6. W16 final benchmark/freeze/release tag остаются только следующим планом.

Матрица раздела 1 и feature freeze сохраняются. После завершения runtime/UX и
correctness — clean measured commit, обе очередности fresh EU benchmark, отчёт,
повтор ТЗ/main/open-PR аудита, отдельный PR и exact-head CI.
