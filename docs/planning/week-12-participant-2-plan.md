# Неделя 12: ML + Scenario routing — план участника №2

Статус: план, не реализация. Дата: 9 ноября 2026.
Основной исполнительный план W12. Структура соответствует
[заданию W10](week-10-participant-2-handoff.md): вход, scope, этапы,
результаты, проверки и передача. Исторический контекст:
[общий план](weeks-11-12-participant-2-plan.md),
[фактический отчёт W11](week-11-participant-2-report.md).
Факты о main/PR и gates ниже заменяют устаревший снимок общего плана.
Будущая ветка: `konash/week-12-participant-2-ml-scenario-routing`.
Подробный порядок действий исполнителя, контрольный граф и отдельные тест-кейсы:
[пошаговое задание W12](week-12-participant-2-handoff.md). Читать оба документа;
этот файл задаёт scope/контракты, задание — последовательность и критерии перехода.

## 0. Как принять задание и что проверено сейчас

Прочитать этот файл целиком, README Week 12 №2, CONTRIBUTING и затрагиваемые
contracts. План не является командой начать код или публиковать PR.
Текущая ветка `konash/plan-week-12-participant-2` содержит только документы.
При реализации использовать отдельную feature-ветку от свежего main, один Issue
и один PR W12; не продолжать закрытую W11 и не переносить её squash-коммиты.
Пользовательские изменения и старые worktrees сохранять; без reset/clean,
автоматического stash, force push и удаления remote refs.

Снимок проверки 9 ноября 2026:

| Объект | Зафиксированное состояние |
|---|---|
| main | `6ba3a66068750d7e263b76e663b311d41e380cdf` |
| W11 №2 | #43 merged; также приняты #40/#41 |
| W11 CI | Head `c663402`: [8/8 jobs success](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/42682947579); 21 native boundary tests и 4 Scenario API E2E с настоящим PostGIS; repeat bootstrap прошёл |
| Единственный открытый PR | #44, README, head `5d4854c21588bedf313d76d735b00c3176cb0241` |
| Проверка #44 | Diff меняет только README; три пункта W12 №2 и общий checkpoint сохранены. Merge-tree текущей основы с #44 чистый |

Повторная сверка при детализации: main и head #44 остались теми же.
Весь блок Week 12 (№1/№2/№3, checkpoint, feature freeze) в обоих README
совпадает дословно. Проверены ссылки и структура плановых документов.
Уточнены baseline без сценарных блокировок, native trace lookup/stable metrics
и [исполнительное задание с числовыми критериями](week-12-participant-2-handoff.md).
Эти проверки относятся к плану; реализация и её CI ещё не выполнялись.

В #44 сохранена фраза об отдельной persisted W11 приёмке. Различать фактически
пройденный CI выше и формальное согласование SQL design №1 / migration №3.
Ни одно из них не подменяет приёмку финальной ML-модели W12.
Это проверка текущей основы; отсутствие конфликтов будущего кода ещё не доказано.

### Матрица методического задания

Источник: [README Week 12 на проверенном main](https://github.com/GOGSIM/freight-disruption-radar/blob/6ba3a66068750d7e263b76e663b311d41e380cdf/README.md#L975).

| Пункт №2 / checkpoint | Этап | Обязательное доказательство |
|---|---|---|
| ML edge risk fully wired into router | W12.1–2 | Реальный prediction batch → pybind → C++; известный риск меняет optimum, metadata совпадает |
| Risk segment diagnostics | W12.3–4 | Ordered segments того же result; источники/метрики/геометрия согласованы; table↔map |
| Scenario + ML combined route | W12.2, W12.5 | Override 0/1/inherit, block поверх той же модели; baseline и другие requests неизменны |
| hazard→prediction→explanation→weights→route→block→new route | W12.5 | Сквозная приёмка с принятой моделью №3 и Risk Factors №1; воспроизводимая identity каждого шага |

### Что уже есть и что действительно нужно добавить

- `ml/inference/service.py`: RiskPredictionBatch уже имеет pack/graph/hazard/
  impact/feature-schema/model/time и edge probabilities. Не считать это final
  registry/calibration/SHAP. Network/source-release/calculation/batch identity
  требуется согласовать с №3, а не приписывать существующему schema.
- `backend/app/routing.py`: W7 ML→native compare уже работает; W11
  `scenarios.py` получает prediction и вызывает production `scenario_path`.
  Не создавать второй router и не повторять эти недели.
- `scenario-workspace.js`: baseline и scenario — два отдельных HTTP расчёта;
  сейчас закрепляется model_version, но не immutable prediction batch.
  Одинаковая версия модели сама по себе не гарантирует одинаковые features.
- `scenarios.py` делает `overlay.update(manual_risk)`, затем передаёт один набор
  рисков в native. Для W12 diagnostics источник model/scenario уже неотличим
  из этих объединённых массивов. Раздельные provenance нужно сохранить до merge.
- `RiskPredictionBatch.overlay()` строит dict: duplicate IDs нельзя проверять
  после этого преобразования. Проверять исходную последовательность до свёртки.
- `ScenarioOverlay`, GIL release, directed blocking и signed-int64 уже приняты.
  `RouteResult` содержит агрегаты, но не per-segment trace. Новая trace additive.
- `contracts/mvp-v1.md` запрещает включать ML/routing DB-dashboard без доказуемой
  source-release/impact-calculation identity. W12 не снимает этот запрет одним
  совпадением event ID или graph_version; EU ML тоже остаётся unavailable.

## Разрешённые изменения и внешние зависимости

| Область | Действия №2 | Владелец зависимости |
|---|---|---|
| C++/pybind | Request-local composition, native trace и её validation/tests | №2, boundary review №3 |
| Routing UI | Segment diagnostics, подсветка, передача explanation context | №2, frontend review №1 |
| Python routing/scenarios | Минимальный согласованный transport/context стык, без второго cost engine | №3 совместно с №2 |
| Versioned diagnostics schema/OpenAPI | Предложение, fixtures, consumer validation; endpoint согласовать до реализации | №3 |
| Registry/calibration/XGBoost/SHAP | Принимать через согласованный контракт; не реализовывать за №3 | №3 |
| SQL design и Risk Factors | Передать требования identity/segment links; не создавать конкурирующий экран | №1; migrations №3 |

Перед зависимым этапом получить: model capability/domain и artifact metadata;
immutable batch identity/retention; diagnostics transport; Explanation API и
Risk Factors deep-link contract. До готовности можно выполнять независимые
native/tests/consumer fixtures, но полный checkpoint остаётся открытым.
Предложенные ниже имена методов/полей не объявляются принятыми API.

## Цель и входные условия

Завершить три пункта №2: ML edge risk fully wired into router, risk segment
diagnostics, scenario+ML combined route. Общий checkpoint:
hazard→prediction→explanation→edge weights→safe route→block another edge→new route.
Финальная модель/calibration/SHAP/registry — поставка №3; Risk Factors UI — №1.

Перед веткой получить свежий main и проверить, что W11 №2, scenario API №3 и
их контракт действительно приняты. Ветку создать от этого main. Не копировать
W11 и не делать stacked PR. До готовности final ML/explanation contracts
проверять независимые native/tests можно только после W11; scientific/final
acceptance оставить открытым. Synthetic fixture допустима для CI с явной маркировкой.

## W12.1. Зафиксировать ML и diagnostics boundary

1. Сопоставить реальные schemas/service №3 с RiskPredictionBatch и risk-overlay-v1.
   Уже существующий W7 pipeline не переписывать: определить недостающие metadata,
   context validation, final model integration и per-segment observability.
2. С №3 согласовать immutable prediction identity: pack, network release,
   graph_version, hazard/impact calculation, feature schema/cutoff, model registry
   entry/run/version и calibration, prediction batch ID/time. Поля транспортного
   envelope — по принятому API, без самостоятельного расширения frozen response.
   Если ID выводится из fingerprint, алгоритм и канонизация версионируются.
3. Model selection/promotion разрешаются сервером, не клиентским путём к файлу.
   Requested model и фактическая версия должны совпадать. Feature/graph/impact
   несовместимость, stale scenario, unknown/duplicate predictions — error;
   unavailable artifact/service — явная недоступность, не fixture fallback.
4. Роутер получает конечные calibrated probabilities [0,1] из того же batch,
   которому принадлежит explanation. Calibration применяет №3 один раз;
   C++ не калибрует повторно и не обучает модель. Threshold предназначен для
   согласованного отображения/классификации, не автоматической блокировки рёбер.
5. Partial batch разрешён прежним risk contract: отсутствующее ребро наследует
   base_risk, а не ML=0. Готовый empty batch отличать от pending/failed/unknown
   calculation. В диагностике coverage/source видимы; нельзя называть fallback
   подтверждённой ML оценкой или превращать отсутствие расчёта в «риска нет».
6. С №1/№3 определить additive diagnostics API/schema. Предложение: отдельный
   versioned response с calculation/route identity и ordered segments; не менять
   старый RouteComparisonResponse без новой согласованной версии/contracts/tests.
   Владельцем endpoint/OpenAPI остаётся №3, native payload и consumer — №2.

Не планировать новые ML features, scientific EU validity или собственный registry.
EU с неподтверждённой моделью остаётся shortest + blocked scenario согласно
нынешнему #41. Manual risk для EU не включать без отдельного принятого capability
contract; manual override не считается EU ML inference.
Общий ML checkpoint выполняется на наборе с валидным model/feature context.
Synthetic dev-mini E2E не является научной оценкой final real-data модели.

## W12.2. Один согласованный ML + scenario расчёт

Файлы №2: ScenarioOverlay/RiskField и routing.hpp/dijkstra.cpp при реальной
необходимости; additive pybind boundary; backend routing boundary и consumer
tests с настоящим RouterGraph совместно с №3. Не трогать обучение/SQL registry за коллег.

До кода выбрать с №3 способ закрепления batch. Предпочтение — additive
серверный calculation, возвращающий связанные baseline/scenario/diagnostics
из одного захваченного context. Альтернатива допустима только при принятом
immutable batch token и серверной гарантии его повторного использования:
два запроса UI передают token, не просто model_version. Нельзя оставлять
два независимых inference и затем сравнивать их как один эксперимент.
При истечении retention token вернуть явную недоступность и новый calculation,
а не незаметно восстановить старый result новой моделью.

Порядок одного calculation:

1. Зафиксировать snapshot и endpoints: neutral coordinate origin, полный
   target-state set. Прочитать принятую immutable scenario revision.
2. Получить один принятый prediction batch; проверить весь context и все IDs.
   Не запускать разные model predictions для baseline/shortest/safest/scenario.
3. Составить request-local effective risk: scenario override, иначе prediction,
   иначе base_risk; отдельно blocked set. Сохранить provenance каждого источника.
   Не менять prediction object и не сохранять scenario overrides в model cache.
4. Baseline считается с этим batch без scenario, scenario — с тем же batch и
   overlay. В обоих случаях shortest оптимизирует физическую distance, safest —
   distance*(1+lambda*effective_risk). Сценарные blocked исключены из сценарных
   shortest и safest. Baseline вычисляется без блокировок и overrides сценария.
5. Native RouteResult содержит физическую distance, прежние metrics/status.
   Lambda=0 равен shortest на том же overlay, включая tie policy. Возвращение
   «safest» не обещает минимальный max/weighted risk: оптимизируется именно cost.
6. Из этого же effective context сформировать diagnostics и связать объяснение.
   Между result и diagnostics не перечитывать активную модель/сценарий: при их
   смене создать новый calculation, старый остаётся воспроизводимым.

Детерминированность: фиксированное содержимое graph/model batch/overrides даёт
одинаковый результат. Никаких request-specific полей в cached Graph и глобального
«текущего scenario». Empty scenario равен обычному ML запросу. Пустой partial
model overlay не отключает block/manual override. После error/cancel другой
запрос не наследует state. Настоящая concurrency проверяется, не имитируется
двумя последовательными calls под удерживаемым GIL.

## W12.3. Native risk segment diagnostics

Цель — объяснить конкретный рассчитанный маршрут, не показать отдельный
несогласованный список предсказаний. Предложить №3 contract и fixtures прежде кода.

Предлагаемая реализация №2: additive native method получает раздельные
model arrays, manual arrays, blocked set, source/target states и lambda;
создаёт существующие RiskField + ScenarioOverlay и вызывает прежний kernel.
Возвращает прежний RouteResult внутри нового envelope плюс ordered trace.
Точное имя и signature закрепить в новом contract до реализации. Старые
`scenario_path`/`scenario_overlay_path` и их production alias сохранить.
Trace строится из результата поиска и тех же owned данных, без второго поиска,
нового inference или восстановления источника по равенству чисел риска.
В текущем Graph нет публичного edge-by-ID accessor: для trace допустим lookup
в outgoing_edges соответствующего RouteResult.nodes[i] с проверкой edge/to.
Не сканировать весь EU graph для каждого сегмента и не добавлять изменяемый
глобальный lookup/cache. Общую формулу cost переиспользовать внутри native;
не копировать её в расходящиеся ветки trace и поиска. Существующий устойчивый
расчёт weighted risk со scaling сохранить, в том числе для subnormal lengths.
Если manual risk совпал с model value, source всё равно `scenario`.
После копирования и проверки Python input native search/trace освобождает GIL;
Python payload создаётся после его захвата. Ссылки на временные arrays не хранить.

- Ordered segments соответствуют `edge_ids` выбранного native result, включая
  повторения, если контракт пути их допускает. ID остаются signed-int64 strings
  в REST и strings/BigInt на frontend. Не сортировать route по числовому edge ID.
- На сегмент: distance_m, base risk, nullable model probability, nullable scenario
  override, effective risk, source (`scenario`/`model`/`base`), принадлежность
  варианту, геометрия/ссылка на неё и provenance общего calculation.
- Objective contribution, если показывается, вычисляется native по тому же
  правилу поиска. JS/Python не реализуют второй cost engine. Новый native
  diagnostics method/trace additive; старый dict RouteResult не ломать.
- Сумма physical lengths согласуется с route distance; weighted/max metrics
  воспроизводятся из effective risks с принятой numeric precision/rounding.
  Проверить float32 narrowing и epsilon, без неявного clamp invalid input.
  В контракте различить исходную probability и значение после native precision,
  если показываются оба; aggregate metrics проверять по фактически применённому
  значению. Weighted average при positive distance не превосходит max с согласованным
  допуском. Нулевой objective contribution у ребра нулевой длины не делит на ноль.
- Blocked edges не появляются в выбранном path. В rejected/changed edge panel
  их можно показать отдельно, но не как traversed segments.
- Геометрия получена из того же snapshot/file/PostGIS в порядке и направлении
  route, без line между несвязанными точками. Same-node result: ноль segments,
  geometry=null, нулевые metrics. Unreachable/unavailable: нет выдуманной trace.
- Для EU history states сохраняется связь transition→physical directed segment;
  не склеивать reverse и разные направления из-за одинаковой геометрии.
  Рисковые metadata должны соответствовать тому же mapping, что block в W11.
- Diagnostics response связан с variant + endpoints + graph/model/impact/scenario
  revision и calculation ID/fingerprint. Поздний ответ другого расчёта отвергается.
  Политика pagination/ограничения размера согласуется с №3: не отправлять весь
  EU graph ради сегментов одного пути и не обрезать diagnostics без явного статуса.

Итоговый payload/endpoint становится принятым только после совместного review.
Отсутствие новой версии у №3 не компенсировать добавлением полей в frozen v1.

## W12.4. Frontend routing diagnostics и связь с Risk Factors

Изменения: небольшой модуль `routing/risk-segments.js` и tests; route comparison,
Scenario Simulator, production build/config и shared map adapter по необходимости.
Risk Factors экран №1 остаётся единственным владельцем отображения SHAP.

1. Показать model/batch/scenario/context того результата, который сейчас на карте.
   Источники risk различимы; fallback/нет prediction/недоступная модель подписаны.
2. Таблица или панель выбранного route segment: distance, effective risk, base/ML/
   scenario values и источник. Выбор строки подсвечивает правильный directed edge,
   выбор ребра выбирает строку. Reverse/overlapping state geometry различать IDs.
3. Дать переход к Risk Factors/Explanation API №1/№3 с теми же edge/context IDs.
   Не пересчитывать SHAP в браузере и не выдавать модельное объяснение за объяснение
   пользовательского override. При manual override явно показать, почему active
   risk отличается от model risk; SHAP относится к модели, не к блокировке.
4. Сохранить сценарный поток: выбрать ещё одно ребро, blocked→новый расчёт,
   показать новый route/diagnostics и сопоставимый baseline того же ML batch.
5. Любое изменение hazard/model/scenario/pack/endpoints инвалидирует старые
   diagnostics и выбранную строку; AbortController+generation/context checks.
   Response другой версии не накладывается на текущие roads/results.
6. Loading/retry/empty/no model/partial coverage/unreachable и explanations
   unavailable показываются отдельно. Недоступное explanation не делает native
   маршрут выдуманным, но полный W12 checkpoint ещё не закрыт.
7. Сохранить keyboard navigation, BFCache/dispose, production imports и масштаб
   длинного маршрута. Не менять остальные analytics/MVP страницы без причины.

## W12.5. Тесты и общий checkpoint

Новые tests назначать в CTest/native pybind E2E/Node tests, не только в Python
job, где native может отсутствовать. Полный CI набор — в общем документе.

| Уровень | Доказательство |
|---|---|
| C++ composition | Model high risk меняет safest; scenario override 0/1/null переопределяет/наследует; blocked нельзя обойти высоким/нулевым риском |
| Optimum/metrics | Lambda0, distance objective vs risk objective, A*/Dijkstra под блокировками, physical distance, per-segment aggregate metrics, finite overflow |
| Identity | Wrong pack/network/graph/model/impact/scenario; duplicate/unknown predictions; requested vs actual model; old/native methods compatibility |
| Isolation | Shared Graph + общий неизменяемый prediction batch + сценарии A/B + baseline; sequential и concurrent; после исключения; model input checksum unchanged |
| Partial/unavailable | Partial/empty-ready batch vs absent/pending/failed; base fallback виден; EU ML unavailable остаётся; no silent US model |
| Diagnostics | Path order/IDs/geometry, correct risk source и explicit0, route fingerprint, same-node/no segments, unreachable/no fake values, metrics rounding |
| API integration №3 | Один batch на сравнение, registry/cache не отравлен, immutable result и graph identity, real native call, versioned OpenAPI + examples |
| UI №1/№2 | Table↔map, correct explanation context, manual override label, late diagnostics discarded, model/pack switch, errors, browser lifecycle |

Полный демонстрационный сценарий:

1. Поднять чистый принятый backend/DB/model + текущий native/UI. Зафиксировать
   model/feature/graph/calibration identity; выбрать поддерживаемый hazard.
2. Получить реальный prediction batch и explanation через API №3, открыть
   объяснение в Risk Factors №1; убедиться в совпадении prediction/context.
3. Проверить передачу этих probabilities в C++ и отличие safest от shortest на
   тесте с известным рисковым обходом. Числа и objective не вычислять в JS.
4. Открыть per-segment diagnostics и проверить путь/geometry/aggregate metrics.
5. Заблокировать ещё одно использованное ребро: новый scenario route проходит
   допустимый detour, не содержит blocked IDs. Model batch не изменился.
6. Одновременно обычный route и второй scenario дают собственные результаты;
   baseline после сброса идентичен исходному, base graph checksum/metadata прежние.
7. Повторить после reload, с failure/retry и explicit zero override; errors
   не оставляют старый successful path как якобы актуальный.

Synthetic CI fixture делает тест детерминированным; отдельный acceptance с final
artifact №3 подтверждает scientific/model integration на его допустимом domain.
Не скачивать/обучать модель в HTTP request или frontend. Сборочные tests используют
минимальный воспроизводимый artifact, создаваемый по принятой процедуре №3;
бинарные model artifacts и raw datasets в Git не добавлять.

## W12.6. Выход, reviewers и feature freeze

Ориентир №2 — 13 часов: contract/model review 2, composition/boundary 3,
diagnostics/UI 4, integration/CI/report 4. Внешние зависимости учитывать отдельно.
Не сокращать correctness/CI ради оценки и не превращать W12 в W13 performance проект.

- Три пункта №2 выполнены и привязаны к evidence; W11 regressions сохранены.
- Общий checkpoint продемонстрирован через API/native/UI с принятой моделью
  и explanation. Mock explanation и старый W7 artifact сами по себе не acceptance.
- Все required GitHub checks на точном head успешны; main/open PR conflicts
  пересверены по реальным heads и совместному runtime, не по старым #40/#41 SHA.
- Native boundary review №3, shared diagnostics/UI review №1; scientific model
  metrics и SHAP implementation не объявляются результатом работы №2.
- До feature freeze: immutable graph, block/override/isolation, model provenance,
  correct route/diagnostics, error/zero/unreachable и clean-start green.
  Не вводить новые крупные features, пока есть незакрытый Must-have.
- Отчёт содержит exact SHA, команды, passed/skipped/limitations, ссылки на
  принятые контракты и владение зависимостями. Никаких результатов будущих tests
  или обещаний отсутствия конфликтов для ещё не написанного кода.

## W12.7. Очерёдность коммитов и результаты этапов

Каждый следующий зависимый этап начинается после проверки предыдущего.
Коммиты небольшие, Conventional Commits; staging только просмотренных путей.

| Этап / коммит | Вход | Конкретный результат и проверка |
|---|---|---|
| 1. `docs(contracts)` | Свежий main, accepted W11, договорённости №1/№3 | Версионированный diagnostics/context contract, валидные/error/zero fixtures; старый OpenAPI совместим; список ещё открытых зависимостей |
| 2. `feat(router)` | Принятый native contract | Additive composition/trace на прежнем kernel; CTest проверяет provenance, optimum, изоляцию и агрегаты |
| 3. `feat(bindings)` | Этап 2 | Раздельные model/manual inputs, строгая boundary, GIL release, owned arrays; реальные pybind tests |
| 4. `feat(routing)` | Принятый server batch/diagnostics transport №3 | Минимальный API/native стык с общей identity; real RouterGraph, call-count/batch-drift tests; старый REST неизменен |
| 5. `feat(frontend)` | Этап 4 и deep-link №1 | Routing segment panel в существующем workspace; map↔table, error/lifecycle/zero/stale tests и production build |
| 6. `test(integration)` | Все accepted dependencies | Реальная DB/model/native/UI приёмка, clean/repeat Compose, финальный отчёт и точный CI head |

Предлагаемые новые файлы (имена окончательно закрепить на этапе 1):
`contracts/route-risk-diagnostics-v1.md`, fixtures в `contracts/examples`,
`cpp-router/tests/risk_diagnostics_test.cpp`,
`backend/tests/test_week12_risk_diagnostics.py`,
`backend/tests/test_week12_scenario_ml_e2e.py`,
`frontend/src/features/routing/risk-segments.js`,
`frontend/tests/risk-segments.test.mjs`. Новый C++ test добавить в CMake;
native Python test — в cpp-pybind; persisted E2E — в Compose job.
Имена методов и fixtures в командах CI сверить с фактическими файлами.

До публикации отдельно сверить diff со scope. Обучение final candidate, новые
таблицы registry, SHAP computation и полный Risk Factors экран не включаются
в коммиты №2. Любая необходимая shared правка снабжается integration test и review.

## W12.8. Проверки и воспроизведение GitHub CI

Текущий workflow имеет восемь jobs. Перед реализацией перечитать его целиком;
если main добавит проверки, сохранить и новые. Нельзя ослаблять assertions,
убирать DB tests или добавлять blanket skip ради зелёного результата.

| Job | W12 gate |
|---|---|
| repository-sanity | Contract fixtures — валидный UTF-8 JSON; никаких secrets, raw/artifacts/build output |
| python-bootstrap | Compileall, environment/smoke, полный pytest и существующие ML CLI; native отсутствие допустимо только в штатных optional tests |
| cpp-bootstrap | Чистый configure/build/CTest, существующие smoke и W10 benchmarks; W12 cases discoverable |
| cpp-pybind | Обязательный импорт только что собранного модуля; W11 boundary + consumer tests и новые W12 diagnostics tests явно запускаются |
| frontend-bootstrap | Node 24, npm ci, typecheck/test/build, syntax checks новых модулей; статические production imports работают |
| db-bootstrap | Все прежние migrations/rollback/seed/idempotency; дополнительные shared tests согласовать с №3, SQL design с №1 |
| docker-api-native | Новый method действительно в image, сохранены EU artifacts/startup/geometry/native smoke |
| week8-compose | Чистый bootstrap, старый MVP и W11 Scenario E2E, W12 persisted E2E, повторный bootstrap/restart |

### Локальная последовательность

Команды ниже — шаблон выполнения после реализации, сейчас они не запускались.
Работать из корня feature checkout. Нужны uv, Node 24/npm, CMake, C++20 compiler
и для persisted checks Docker/Compose. Windows: использовать Developer PowerShell
с установленными MSVC Build Tools либо согласованный GCC/Ninja toolchain.
Ошибка `nmake not found` означает отсутствующий build tool/environment; не
продолжать со старым CMake cache. Для другого generator — новый build directory.

PowerShell: после каждой внешней команды останавливать цепочку при ошибке:

```powershell
function Assert-Week12Exit {
  if ($LASTEXITCODE -ne 0) { throw "Week 12 command failed: $LASTEXITCODE" }
}
uv sync --all-extras
Assert-Week12Exit
$week12Python = uv run python -c "import sys; print(sys.executable)"
Assert-Week12Exit
$week12Pybind = uv run python -m pybind11 --cmakedir
Assert-Week12Exit
cmake -S cpp-router -B build/week12-native `
  -DBUILD_TESTING=ON -DFREIGHT_ROUTER_BUILD_PYTHON_MODULE=ON `
  "-DPython3_EXECUTABLE=$week12Python" "-Dpybind11_DIR=$week12Pybind"
Assert-Week12Exit
cmake --build build/week12-native --config Release --parallel
Assert-Week12Exit
ctest --test-dir build/week12-native -C Release --output-on-failure
Assert-Week12Exit
```

Далее определить фактический output module: у single-config generator это
обычно `build/week12-native`, у multi-config — его `Release`.
В `PYTHONPATH` явно поставить найденную директорию и корень checkout, используя
`[IO.Path]::PathSeparator`; проверить `freight_router_py.__file__` именно там и
наличие нового W12 method. Затем тем же Python выполнить полный `pytest -q`
и адресно новый W12 suite: его отсутствие/skip в native job — ошибка gate.
Не подменять модуль старой W10/W11 сборкой или Python GraphAdapter.

В frontend выполнить `npm ci`, `npm run typecheck`, `npm test`, `npm run build`
с проверкой exit code после каждой команды. Для browser QA явно указать
локальный `VITE_API_URL`: default build может обращаться к deployed demo API.
Проверить production HTTP build, reload, первое открытие без URL и dispose.

Persisted acceptance: отдельный Compose project `freight-week12-ci`, чистая
test-БД/volume; обычные пользовательские volumes не удалять. Повторить шаги
текущего `week8-compose` с этим project name, затем W12 DB/native E2E и повторный
bootstrap. Подтвердить в logs, что W12/Scenario tests выполнены, а не skipped;
сохранить `compose config`, логи, native path и artifact identity. Cleanup только
созданного disposable project. Docker отсутствие записать как ограничение:
storage double полезен для unit/consumer tests, persisted gate закрывает реальный CI.

### Особые регрессии из прежних review

- risk_lambda только внутри risk_context; default bootstrap сохраняет context;
  explicit zero не превращается в default lambda/risk, boolean/string risk отклоняется.
- Полный canonical signed int64: min/max, 0, -1; без JS Number для IDs;
  duplicate/unknown/nonfinite/out-of-range отклоняются до dict/поиска/zero route.
- Same-node: пустые edges/segments, geometry=null, нулевые metrics; positive
  distance требует непустых edges/geometry. Risk rounding согласован с frontend.
- После successful A → unreachable/error B карта и diagnostics не показывают A.
  Поздний save/compute/diagnostics/explanation после edit/reset/pack switch игнорируется.
- Реальная production boundary с GIL release, без test-only переименования graph.
- Readiness/lazy pybind, старый US flow, EU exact directed transition и turn
  restrictions, полное множество destination states и прежние версии graph сохранены.
- PostGIS extension перед её функциями; migrations/seed/повторный bootstrap
  остаются исполнимыми. Workflow fail-fast, без скрытия exit code последующим выводом.

## W12.9. Main и открытые PR: порядок сверки конфликтов

1. Перед кодом, после изменения shared contract и перед push получить main и
   список открытых PR через GitHub. Fetch только main и heads текущих открытых
   PR; без prune/удаления refs и без повторного fetch закрытых веток.
2. Сохранить SHA main/нашей ветки/PR. Сейчас #44 затрагивает только README;
   W12 план пишет собственный файл и не правит README параллельно без причины.
   Если появятся №1/№3 W12, перечитать их contracts/schema и patches целиком.
3. Выполнить `git merge-tree --write-tree --name-only HEAD origin/main`, затем
   для каждого открытого PR. Проверить exit code: найденный tree SHA сам по себе
   не означает отсутствие content conflict.
4. Проверить semantic intersections: `scenarios.py`/ML identity, schemas/OpenAPI,
   pybind signatures/alias, frontend Risk Factors/workspace/build и workflow.
   Совпавшие поля/имена не доказывают одинаковые units/null/version semantics.
5. Создать временное интеграционное дерево с корректными родителями для всех
   совместимых зависимостей. Проверить совокупность, а не только пары: native,
   Python, Node, OpenAPI, DB/Compose. Чужую реализацию не копировать в наш scope.
6. При принятии зависимости обновиться от фактически принятого main; после
   squash не переносить повторно старые commits. Конфликт решать построчно,
   сохраняя чужие проверки и поведение; без массовых ours/theirs.
7. Перед PR повторить fetch/status/diff checks и матрицу ТЗ; после push дождаться
   всех required checks **точного head и актуального main**. Если main обновится
   содержательно во время CI — повторить совместную проверку и нужный CI.

Проверка текста плана с #44 не обещает бесконфликтную будущую реализацию.
Публикация review/сообщений и merge выполняются только в рамках команды
пользователя; сам этот документ дополнительных полномочий не выдаёт.

## W12.10. Итоговая передача

Создать `docs/planning/week-12-participant-2-report.md`: матрица трёх требований,
фактические SHA/команды/exit codes/passed/skipped, имена модели/batch/contract,
CI URL, конфликты и ограничения. Приложить пример diagnostics и короткий
скриншот/запись полного checkpoint; synthetic и final model acceptance разделить.
Один W12 PR: `feat(router): integrate Week 12 participant 2 ML and scenario routing`.
Передать №3 native/context review, №1 shared UI review. Не объявлять работу
всех участников результатом №2 и не закрывать final checkpoint до dependencies.
Если они не готовы, записать точный незакрытый gate и завершённые независимые
этапы; не заменять Explanation API фиктивным успехом.
