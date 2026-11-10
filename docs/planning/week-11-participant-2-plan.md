# Неделя 11: Scenario Simulator — план участника №2

Статус: план, не реализация. Дата: 9 ноября 2026.
Обязательное дополнение: [общий план, ownership, CI и review gates](weeks-11-12-participant-2-plan.md).
Ветка будущей реализации: `konash/week-11-participant-2-scenario-simulator`.
База — актуальный main; не текущая W10 и не незалитая ветка коллеги.

## Цель и граница готовности

Пользователь открывает Scenario Simulator, выбирает направленное ребро,
блокирует его или задаёт риск и получает реальный пересчитанный маршрут.
Baseline и другие запросы продолжают использовать неизменный общий Graph.
Карточка draft, перекрашенная preview map и native unit test по отдельности
не закрывают DoD. Полный API/persistence — зависимость №3, не новая наша подсистема.

## W11.0. Вход и последовательность

1. Сверить main/open PR по общему плану; проверить base/working tree.
2. Прочитать main routing.hpp/dijkstra.cpp, pybind_module.cpp, RouterRegistry,
   RouteCompareRequest, risk-overlay/route-result contracts, UI scaffold/tests.
3. Проверить статус #40: пока открыт, прочитать его точный head. Для core работы
   main достаточен; shared scenarios.html/build/overlay интегрировать после
   принятия #40 либо после согласования точного integration diff с №1.
   Не cherry-pick всю ветку №1 и не объявлять её код своей реализацией.
4. Прочитать появившийся draft #41: contracts/scenario-v1.md, scenarios.py,
   scenario_store.py, migration, native scenario_path/RiskField и simulator UI.
   Сначала составить delta: что уже покрыто, что требует correction/review и
   что из №2 ещё отсутствует. Не реализовывать выполненные коллегой части заново.
   Подтверждённый main↔#41 conflict compose.yml разрешает совместная интеграция.
5. До реализации boundary согласовать различия #40/#41 с №1/№3. Не утверждать
   draft URL или error code как уже принятый public API.
6. Доработать native core→binding→принятый orchestration→UI→integration/CI.
   Пока API не принят, продолжать независимую core работу; зависимый DoD открыт.

## W11.1. Contract-first

Основа `scenario-overlay-v1` из #40: graph_version, unique directed edge_id,
strict boolean blocked, finite nullable risk_override [0,1]; false/null
нормализуется удалением no-op; empty overlay возвращает baseline.

До кода №1/№3 подтверждают:

- Server resource содержит scenario identity, pack, network release, graph
  version, revision/publication semantics; если принят owner model, owner
  извлекается сервером. Local-only режим без owner из #41 документируется явно. Клиентский
  graph_version не заменяет FK identity и проверку доступа.
- Published scenario неизменен; правка создаёт копию/новый ID. Один расчёт
  читает одну committed версию; baseline/scenario results привязаны к ней.
- Порядок риска: scenario override → model risk → base_risk. blocked имеет
  приоритет над любым риском; null наследует, явный 0 не теряется через `or`/`??`.
- Блокировка не направляет граф назад, не запрещает автоматически reverse edge,
  не меняет расстояние, topology или turn restrictions.
- Полные IDs/snapshot валидируются до поиска, включая unknown/duplicates,
  invalid inputs на same-node/unreachable маршруте. Ошибочный overlay не скрывается
  тем, что конкретный путь не посетил ошибочное ребро.
- Какие операции create/read/edit-copy/compute/history уже предоставляет №3,
  как RouteCompareRequest.scenario_id включает сценарий, как получать roads,
  базовый маршрут, результат и версию. Не придумывать второй transport протокол.
- Для shortest-only без ML: route request без fake risk_context; scenario-level
  risk semantics/доступность второго варианта явно согласовать. Если без модели
  разрешён эксперимент с base/manual risk, UI так и подписывает его. Не выдавать
  fixture/base риск за ML и не обходить запрет EU ML вызовов.
- Unknown scenario/edge, access rejection по принятой политике, stale graph/model, unavailable service,
  native unreachable имеют разные согласованные error/status пути. В частности,
  непустой scenario_id никогда не должен молча давать baseline route.

Конкретные URL, Pydantic fields и HTTP mapping финализирует №3. До готовности
интерфейса допустим тестовый adapter, но не production mock под тем же URL.

Имеющийся draft #41 предлагает `/scenarios/resolve-edges`, POST `/scenarios`,
GET `/scenarios/{id}`, прежний `/routes/compare` с scenario_id и
GET `/scenarios/{id}/results/{result_id}`; result ID передаётся header
`X-Scenario-Result-ID`, в том числе при unreachable 404. Использовать этот
проект API как основу review. Проверить CORS expose_headers для чтения header,
restore результата после reload и одинаковое error envelope. Не добавлять
вторую систему маршрутов API. Access policy пока local-only, без accounts:
согласовать это с owner requirement #40, а не обещать privacy, которой нет.
Пустой reset не требует создания server scenario. Полезный draft из 1–500
overrides соблюдать; blocked+manual risk конфликтующие поля нормализовать
по принятому решению №1/№3, а не отправлять неподдерживаемый payload.

## W11.2. Immutable native ScenarioOverlay

Планируемые файлы: новый `include/freight_router/scenario_overlay.hpp` и при
необходимости `src/scenario_overlay.cpp`; routing.hpp/dijkstra.cpp,
CMakeLists.txt и новые scenario tests. GraphSnapshot arrays и ID generation
не менять. Старые signatures и pybind methods сохранить.

#41 уже добавляет blocked set в RiskField, пропуск ребра в общем kernel и два
scenario tests. Провести native review и использовать принятый код как baseline.
ScenarioOverlay можно реализовать отдельным immutable request context,
композирующим существующий RiskField; не заводить два независимых blocked store
в kernel. Название/внутренняя реализация — по review №2/№3, семантика №2 обязательна.

1. Ввести объект с собственным набором blocked EdgeId и собственными risk
   overrides; после валидации он read-only. Не хранить views на временные Python
   массивы или ссылку на mutable frontend state. Проверить принадлежность IDs
   конкретному Graph до публикации объекта; прямой C++ путь проверяет то же.
2. Graph строится loader-ом и после помещения в RouterRegistry используется
   только как const. Строительные add_node/add_edge не превращать в runtime
   editing API. Не копировать весь EU Graph на каждый запрос, не менять
   adjacency, base_risk или глобальный RiskField в setter/reset.
3. Расширить общий search kernel additive overload/context: blocked ребро
   пропускается ДО оценки веса/relaxation, не заменяется бесконечным или большим
   штрафом. На очень длинном/дешёвом альтернативном пути блокировка всё равно абсолютна.
4. active_risk выбирается по согласованному приоритету. Distance-only Dijkstra
   и A* используют риск только в метриках; risk-aware search — и в objective.
   blocked одинаков для shortest/safest/A*. Без overlay прежнее поведение.
5. Сохранить distance*(1+lambda*risk), finite cost checks, physical distance и
   metrics. При lambda=0 risk-aware равен shortest на том же scenario; A* и
   Dijkstra имеют равный distance optimum после удаления blocked edges.
   Heuristic остаётся допустимой: overlay не сокращает физические длины.
6. Сохранить scalar и multi-target пути. Координатный origin — нейтральный state,
   destination — все состояния физического узла; overlay не обходит W10 turn rules.
7. Source==target остаётся zero route даже при блокировке всех исходящих рёбер;
   валидность overlay проверяется заранее. Unreachable не создаёт частичного пути.

Native API proposal, окончательные имена фиксируются с №3 до кода: добавить
scenario-aware методы для distance и risk-aware routing, принимающие immutable
ScenarioOverlay вместе с RiskField, source и targets. Не добавлять scenario ID,
HTTP options или model registry в C++. Результат сохраняет RouteResult shape.

Если после принятия #41 нужны отдельные overloads, отправная точка для review —
`dijkstra_shortest_path_to_any(graph, source, targets, risk_field, scenario_overlay)`,
`astar_shortest_path_to_any(...)`,
`risk_aware_path_to_any(graph, source, targets, risk_field, scenario_overlay, lambda)`;
scalar wrappers используют target-set из одного элемента. Старые overloads
делегируют с пустым scenario, сохраняя результат и ошибки прежнего контракта.

### Особенность EU state-expanded graph

Различать router transition EdgeId и физический направленный сегмент OSM.
У одной геометрии может быть несколько transitions из разных turn histories,
включая neutral-start arc. Явный выбор native EdgeId относится к этому EdgeId;
выбор физического сегмента на карте должен сервером №3 развернуться во ВСЕ
соответствующие переходы выбранного направления. Использовать проверяемый mapping
snapshot/turn-states (incoming_edge_id destination state), не osm_way_id целиком
и не близость координат. №2 предоставляет контракт и fixture на две истории;
№3 владеет geometry/selection→IDs. То же правило для physical risk override.
Без такой трансляции block визуального сегмента можно обойти через другой state.
Если mapping пока недоступен, явно ограничить режим exact transition IDs и
показать это пользователю; физическую road-block capability не объявлять готовой.
Не регенерировать опубликованный EU archive/IDs ради request overlay.

## W11.3. Pybind и точка интеграции №3

- Additive методы RouterGraph: scenario-aware distance, A* и risk-aware paths,
  scalar и target-set coverage; точные arrays/signatures закрепить contract fixture.
- Сначала сохранить/проверить уже предложенный #41
  `scenario_path(source, targets, blocked_ids, risk_edge_ids, probabilities, risk_lambda, aware)`.
  Он уже использует target-set; scalar endpoint может нормализоваться в singleton.
  `aware` должен иметь согласованную строгую boolean validation. A* scenario
  coverage обеспечить core tests и additive adapter, если нужен публичный вызов.
  Не добавлять новый API ради переименования.
- Только если совместный review требует разделить источники до native boundary,
  возможные additive имена: `shortest_path_with_scenario`, `astar_path_with_scenario`,
  `risk_aware_path_with_scenario` и соответствующие `_to_any`. Аргументы:
  source, target(s), model_edge_ids/probabilities, blocked_edge_ids,
  override_edge_ids/probabilities; risk-aware дополнительно risk_lambda.
  HTTP null overrides нормализуются в отсутствие пары, explicit 0 сохраняется;
  blocked и override для одного ребра разрешены вместе, blocked приоритетен.
  Дубли внутри каждого списка — error, пересечение blocked/override — не дубль.
  Массивы model и scenario могут быть пустыми; shape/identity rules неизменны.
- Единая native валидация: one-dimensional equal-length arrays, полный int64,
  unique/existing IDs. HTTP boolean blocked проверяет API №3; binding принимает
  список blocked IDs без truthy coercion. Для другой согласованной array формы
  обязательно различить null/value presence без неявного null→0.
  Probability/lambda проверять ДО float32 narrowing.
  NaN/Inf, strings, complex, bool вместо ID/risk, object conversions и overflow
  отклонять как в прежнем NumericInput. Не forcecast invalid values в валидные.
- В native call не удерживать mutable/shared request data. Lifetime Graph и
  overlay переживает поиск. Если отпускается GIL — сначала полностью скопировать
  inputs, затем выполнять только C++, восстановить GIL перед py::dict/exception.
  Не вводить GIL release без lifetime/thread-safety теста. Core isolation можно
  доказать настоящими C++ threads независимо от GIL.
- Согласованный adapter №3 читает immutable scenario, проверяет pack/release/version,
  строит overlay и вызывает один native search на вариант. Не перестраивает граф,
  не фильтрует geometry после уже рассчитанного пути, не ищет обход в Python.
- Недоступный новый binding даёт explicit unavailable/rebuild diagnostic, а не
  вызов старого метода с проигнорированным scenario_id.
- Проверить без scenario regression: old shortest/risk routes, frozen payload,
  lazy native loading, one registry entry, unknown endpoints/error envelope.

## W11.4. Полный Scenario Simulator UI

Файлы: scenarios.js/html и/или принятый `scenario-simulator/simulator*.js/html`
из #41, общий client/controller при необходимости, `scenario-overlay.js` #40,
минимальные route-planner/config/build adapters, tests. Конкретный primary
entrypoint закрепить с №1/№3: один рабочий simulator, второй URL может вести
к нему, но не поддерживает конкурирующий store. Сохранить существующие ссылки
и явно обозначенный preview, если он оставлен. React/Vite rewrite нет.

Пользовательский поток:

1. Загрузить capabilities/config, выбранный pack/snapshot, roads и endpoints.
   Preview режим обозначить отдельно; API режим работает с API roads. Не смешивать
   fixture roads-preview.json с чужим runtime graph.
2. Получить baseline route. Показать graph/context, длину, доступные risk metrics
   и объяснение недоступного ML; baseline не меняется при редактировании draft.
3. Выбрать направленное ребро/геометрию через карту №1; показать ID/направление,
   включить blocked, задать finite 0..1 risk или очистить для наследования.
   Список изменений позволяет удалить запись, увидеть несколько overrides и reset.
4. Создать scenario через API №3, загрузить сохранённую версию, применить её к
   маршруту. Редактирование published scenario — новая копия. Ошибку сохранения
   не выдавать за успешное применение; только ответ compute показывает новый путь.
5. Показать baseline и scenario разными стилями с легендой; blocked edges и
   risk changes — слой №1. Таблица сравнения distance/risk; дельты только для
   доступных сопоставимых величин, не null→0. Успех может дать тот же optimum,
   если изменённое ребро не использовалось. Unreachable — честное состояние.
6. Reset снимает локальное применение и показывает baseline, не удаляет чужой
   сохранённый resource. Reload не теряет опубликованный scenario ID/смысл.
   Глобальные roads/base source не мутируются.

В #41 уже есть pack selector, baseline/scenario вызовы и selection на MapLibre.
Наша задача — проверить и довести этот поток и интегрировать #40 слой, а не
писать третий simulator. Проверить недостающий risk_context/manual-risk путь,
capabilities и asynchronous lifecycle по фактическому принятому diff.

Lifecycle: один controller управляет draft/selected edge/snapshot/routes;
map component №1 предоставляет callbacks/update/dispose, а не второй независимый
store. Переиспользовать или совместно расширить #40 компонент, сохранить его
валидацию и tests. При смене pack, endpoints, hazard/model/scenario инвалидировать
соответствующий baseline/result/diagnostics, abort старые запросы, generation
guard. После rapid edits поздний response не может восстановить старый draft.
Текущий baseline сравнивать с тем же применённым scenario snapshot, не с новым
значением формы. Loading/error/retry/empty/not configured и keyboard controls
обязательны. BFCache и финальный dispose разделить; не использовать once:true
для pagehide. Новые assets проверять через реальный production entrypoint.

## W11.5. Проверки по поведению

| Уровень | Обязательные случаи |
|---|---|
| C++ scenario | Empty overlay=baseline; block ключевого ребра→объезд; несколько блокировок→unreachable; reverse независим; риск 0/1/null и приоритет; blocked+override; finite/overflow |
| Invariants | Lambda0=shortest; A*=Dijkstra distance; unchanged graph nodes/edges/metadata/risks; one-way, parallel edges, zero route |
| True isolation | Один const Graph: baseline, A blocks e1, B sets risk on e2, baseline снова; exception path тоже не загрязняет; C++ concurrent requests с разными overlays и повторениями |
| Pybind | Old API unchanged; arrays/strict scalars/full int64/lifetime; unknown+duplicate даже для same-node; scalar/target-set; unavailable outdated module |
| EU | Выбранный physical directed segment имеет два state transitions и neutral start; block покрывает все через mapping №3, reverse остаётся; turn restrictions сохраняются |
| API №3 integration | Без scenario, A/B/без scenario на одном registry; scenario graph mismatch; local origin/disabled API и owner errors, если owner model принят; persistence atomic; реальные native calls, не только mock |
| Frontend | Apply/save/load/edit-copy/reset; empty/unreachable; independent drafts; graph/pack switch; invalid risk; abort/late responses; BFCache; нулевой route без SVG point |

Минимальный E2E acceptance: записать baseline IDs/metrics, заблокировать используемое
ребро в A, проверить исключение из обоих вариантов и законный detour; одновременно
получить неизменный обычный baseline и другой B; reset снова даёт исходный результат.
Один повторяемый запуск без threads доказывает отсутствие утечки, но не concurrency.
Mocks пригодны для UI errors; не заменяют backend/native/persistence acceptance.

## W11.6. Выход и приёмка

Ориентир собственных работ — 13 часов: contracts/review 2, core/binding 4,
UI integration 4, тесты/CI/документация 3. Это оценка, не разрешение урезать
требования. Ожидание API/review и исправления внешних зависимостей учитывать отдельно.

- Все шесть пунктов №2 и общий DoD подтверждены tests/browser.
- Shared UI №1 сохранён; API/persistence/SQL принадлежат своим владельцам.
- Требования общих CI/merge gates выполнены на точном head и integration tree.
- Документированы реальные команды native/API/frontend, ограничения DB-free
  режима и clean start; нет зависимости от личного cached Python или build output.
- Review №3 для native boundary и №1 для frontend. W12 не начинать до merge
  и доступности принятой совместной W11 интеграции.
