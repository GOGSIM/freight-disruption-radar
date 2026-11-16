# Пошаговое задание W12 — участник №2

Статус: план для будущей реализации, код не написан. Уточнено 9 ноября 2026.
Основной документ: [план W12](week-12-participant-2-plan.md). Источник объёма —
README Week 12 №2: ML edge risk в router, segment diagnostics, scenario + ML.
Здесь конкретизирован порядок действий; новые API signatures остаются предложением
до согласования contracts. Автоматически писать коллегам или merge PR не требуется.

## 1. Начать с проверяемой основы

1. Прочитать актуальные AGENTS, README, CONTRIBUTING, основной план и contracts:
   route-result-v2, graph-loader-v0, risk-overlay-v1, scenario-routing-v1,
   scenario-v1, mvp-v1. Устаревшие вводные исторических контрактов сопоставлять
   с принятой реализацией, не реализовывать заново W7/W11.
2. Зафиксировать cwd/status, main SHA и открытые PR. Fetch только main и текущие
   открытые heads; пользовательские worktrees не переключать и не очищать.
3. Убедиться, что #43 действительно merged и его код в main после squash.
   Текущая проверенная основа — `6ba3a66`; этот SHA не вечная база будущей работы.
4. Создать отдельную feature-ветку `konash/week-12-participant-2-ml-scenario-routing`
   от свежего origin/main в чистом checkout. При существующей ветке изучить её,
   не пересоздавать. Плановые документы передать явно, без повторного переноса W11.
5. Сохранить baseline results уже существующих CTest, native/Python и Node suites.
   Использовать новую native build directory и проверить путь импортированного
   модуля. Остановиться при failed command, не маскировать failure хвостом log.

Выход: журнал основы с SHA, списком PR, toolchain и фактическими результатами.
Если baseline сломан — воспроизвести причину отдельно до W12 правок.

## 2. Принять решения о boundary до реализации

### 2.1. Identity и владение

С №3 принять server context, включающий фактический graph/network release,
hazard source release, impact calculation, feature calculation/schema/cutoff,
model artifact/registry version и calibration, immutable batch identity.
Это требования к согласованности, а не разрешение самостоятельно добавлять
столбцы/новый registry. Для каждого требуемого значения записать реальный источник
в API/данных, либо явно недостающую зависимость. Не заполнять его выдуманным ID.

`predicted_at` и `model_version` не заменяют batch identity. Одинаковые probabilities
не заменяют feature context. Если fingerprint принят вместо ID, документировать
канонизацию, версию алгоритма, включённые поля и порядок, а не Python hash().
Обновившаяся модель или features создают новый calculation; сохранённый результат
и diagnostics читаются по прежней identity без повторного inference.

### 2.2. Пара baseline/scenario

Предпочтение: один versioned server calculation получает prediction один раз,
считает baseline без сценария и scenario с overrides, возвращает связанные results.
Транспорт реализуется совместно с №3, старый `/routes/compare` shape сохраняется.
Если №3 уже предоставляет immutable batch token, принять его вместо нового
paired endpoint и проверить reuse/retention. До этого не объявлять два обычных
HTTP сравнения одним ML batch. Выбор варианта зафиксировать в contract/fixtures.

На новом comparison baseline разрешено пересчитать с новым batch одновременно
со scenario; тогда UI заменяет оба результата как пару. Нельзя оставить старый
baseline и подписать новый scenario как расчёт на тех же predictions.

### 2.3. Draft native envelope

Предлагаемая структура, точные имена — после review:

- Request: source, target-state set, отдельные model IDs/probabilities,
  manual IDs/probabilities, blocked IDs, lambda, вариант алгоритма.
- Result: прежний RouteResult вложенным объектом и ordered segment trace.
- Segment: ordinal, edge ID, from/to, distance_m, base/model/manual/effective
  risk, source, при необходимости native objective contribution.
- HTTP envelope №3: calculation/batch/graph/model/scenario identity, variant,
  привязка geometry и explanation. ID — канонические строки signed-int64.

Не передавать client probabilities в production вместо доверенного inference.
Проверять risk bool/string/nonfinite/range до приведения типов и ID duplicates
до dict. Сериализация REST ID строками не означает, что native принимает строки.
Нулевой risk — значение; null — наследование. Комбинации action в REST остаются
согласованными с scenario-v1; native отдельно проверяет приоритет block над risk.

Выход этапа: contract + примеры normal/partial/zero/error/mismatch, таблица
HTTP ошибок, integration owner и принятое решение batch reuse. Предлагаемые коды
уточнить по действующему API: malformed input 422, context conflict 409,
unavailable capability 503, unreachable — прежняя семантика и result ID.
Не менять коды существующих endpoint молча.

## 3. Контрольный граф и числовой oracle

Создать маленький directed graph с двумя путями от 1 к 4:

| Edge | Направление | Длина, м | Base risk | Model risk |
|---|---|---:|---:|---:|
| 10 | 1→2 | 100 | 0.1 | 0.9 |
| 11 | 2→4 | 100 | 0.1 | 0.9 |
| 20 | 1→3 | 150 | 0.1 | 0.1 |
| 21 | 3→4 | 150 | 0.1 | 0.1 |

Lambda=2. Координаты выбрать согласованно с допустимой геометрией и длинами,
например близкие WGS84 точки; не делать метрические edges между точками,
разнесёнными на сотни километров. Tie tests строить отдельно и следовать
существующей детерминированной политике, не требовать одинаковых путей при
любых равных optimum разных алгоритмов без соответствующего контракта.

| Case | Shortest | Safest | Дополнительное ожидание |
|---|---|---|---|
| Полный model batch | [10,11], 200 м | [20,21], 300 м | Cost A≈560, B≈360; risks shortest≈0.9, safest≈0.1 |
| Manual 0 на 10 и 11 | [10,11] | [10,11] | Effective 0, source scenario; model 0.9 сохранён |
| Block 10 | [20,21] | [20,21] | В baseline по-прежнему shortest [10,11]; model baseline safest [20,21] |
| Block 10 и 20 | unreachable | unreachable | Нет geometry/trace успешного предыдущего результата |
| Model только для 10 | [10,11] | [20,21] | Edge 11 source base; cost A≈400, B≈360 |
| Ready empty model batch | [10,11] | [10,11] | Base fallback явный, не ML=0; unavailable batch — иной случай |
| Lambda=0 | [10,11] | [10,11] | При том же overlay и tie policy; risk metrics не обнуляются |
| Source уже в target set | [] | [] | Distance/risks=0, segments=[], geometry=null |

Ожидаемые числа математические: сравнение учитывает float32 native risk и
согласованную REST точность. Сумму cost/weighted risk в тестовом oracle можно
проверять независимо; production формула остаётся в общем native коде.
В отдельной конфигурации заменить известный edge на min/max signed-int64,
0 и -1; обновить все ссылки, не использовать эти IDs только как неизвестные.

## 4. Реализовать native composition и trace

1. Сначала написать CTest cases из oracle. Не копировать search kernel.
2. Раздельный RiskField получает model, ScenarioOverlay — manual + block.
   До source/target early return проверить arrays/context/известность IDs:
   неверный request не становится валидным из-за same-node route.
3. Использовать принятые scenario-aware overloads. Baseline использует тот же
   model без ScenarioOverlay; никаких block/manual из scenario в его field.
4. Построить trace после найденного path по его nodes/edges и captured context.
   Сверить edge.from/to и порядок; ordinal позволяет различать повторения
   и выбор одинаково нарисованных transitions. Запрещённое ребро — ошибка.
5. Переиспользовать формулу objective и stable weighted-risk из router.
   Не заменять существующий scaling на наивное умножение subnormal length*risk.
6. Native status invalid_source/invalid_target/unreachable сохранять согласно
   контракту; same-node — успешный пустой путь. Не приписывать всем error states
   нулевые metrics как будто это успешный route.
7. Проверить sequential и настоящие concurrent baseline/A/B на одном const Graph.
   После исключения, завершения и отмены запроса следующие calls независимы.

Выход: CTest oracle, inheritance/explicit-zero/source tests, A*/Dijkstra под
блокировками, destination-state set, overflow/subnormal, graph mismatch и isolation.
Ни cached Graph, ни model batch, ни опубликованный scenario не меняется.

## 5. Подключить pybind и реальные API consumers

1. Новый additive handler принимает owned inputs: сверить одномерность, длины,
   strict scalars, signed-int64, duplicates/unknown/range; затем копирование.
2. После validation освобождать GIL на search/trace; преобразовывать результат
   в Python после захвата GIL. Не хранить Python buffers вне жизни call.
3. Сохранить старые methods и identity `scenario_path`/`scenario_overlay_path`,
   закреплённые W11. Не скрывать несовпадение имён GraphAdapter в тесте.
4. API owner захватывает context и один batch; до overlay() проверяет исходный
   список predictions. Раздельные model/manual values не уничтожаются update().
5. Новый diagnostics payload связывается с реальным returned native path,
   а не с повторным поиском по тому же origin/destination.
6. Поменять минимальный routing transport совместно с №3; backend не вычисляет
   новый shortest/cost. File/PostGIS geometry соответствует исходному snapshot,
   directed path и accepted version. Старые API fixtures продолжают проходить.
7. Consumer tests используют реальный RouterGraph. Unit storage/prediction doubles
   подписаны; отдельно реальная DB/artifact acceptance. В native CI absence
   нового метода или skip W12 cases — failure, не успешный optional import.

Выход: pybind cases и API tests normal/partial/duplicate/mismatch/unavailable,
проверка единственного inference/batch reuse и unchanged predictions после manual.

## 6. Подключить UI без конкурирующего Risk Factors экрана

1. Новый модуль segment diagnostics подключить к существующему workspace.
   Состояние хранит согласованную пару results + trace + captured identity.
2. Response валидировать целиком до замены текущего state. Неверные ordinal,
   edge IDs/order, graph/batch/scenario/variant, числа или geometry отклоняются.
3. Table↔map связывать по calculation/variant/ordinal и directed edge ID,
   не только по координатам или номеру в общем массиве roads.
4. Отображать model/manual/effective/source отдельно. Отсутствующий model —
   «нет prediction / base fallback»; explicit 0 — число 0. Не выводить SHAP
   как объяснение manual override. Explanation link несёт тот же edge/context.
5. Операции load/edit/apply/reset/open/context switch инвалидируют requests,
   geometry и trace вместе. Late explanation тоже проверяет generation/identity.
   На ошибке B после успешного A старые линии/таблица не становятся результатом B.
6. При временной ошибке explanation сохранять корректный route, показывая
   недоступность explanations. Полный checkpoint от этого не объявляется выполненным.
7. Same-node не рисует линию/точку. Unreachable/unavailable имеет собственный
   статус. Для long route соблюдать согласованный лимит/pagination, не обрезать
   trace молча; не скачивать весь EU graph ради диагностики одного пути.
8. Проверить первое открытие без URL: risk_context из config включён; reload
   закрепляет допустимую identity; keyboard selection, pagehide/dispose/BFCache
   не создают повторные handlers и не восстанавливают устаревший state.

Выход: Node controller/validator/page bootstrap tests, production build и browser
QA через локальный API. Указать VITE_API_URL явно, чтобы не тестировать remote demo.

## 7. Обязательные негативные кейсы

| Группа | Набор проверок |
|---|---|
| Типы | bool/string вместо risk/lambda, NaN/Inf, вне [0,1], lambda<0; ID bool/fraction/overflow; двумерные arrays |
| Целостность | duplicate и unknown model/manual/block IDs; mismatch длин; model value равен manual, но source scenario |
| Identity | Другой pack/network/graph/source release/impact/feature/model/batch/scenario; один изменённый context field при тех же вероятностях |
| Drift | Features меняются между двумя HTTP calls при одной model_version; model promotion во время calculation; expired token; чтение старого saved result |
| Приоритет | Manual 0 выше model 0.9; null наследует; block выше всех risk; обратное направление независимо |
| Ошибка/гонка | Reset при save, edit при compare, pack/model switch при diagnostics, поздний explanation, ошибка B после успеха A |
| Изоляция | Baseline+A+B concurrent; общее prediction содержимое до/после; после rejected request; после освобождения входных arrays |
| Геометрия | Path order/direction, разные transitions с одинаковой geometry, zero route, unreachable; чужая graph geometry отклоняется |
| Числа | Risk precision/rounding, objective finite, stable weighted mean, zero route; physical distance не подменяется risk cost |
| Совместимость | Старые REST/native callers, W11 alias, lazy readiness, US/dev-mini; EU shortest/block и запрет неподтверждённого EU ML |

Unknown/duplicate errors проверять и на запросе с source==target: это защищает
от validation после early return. Ready empty batch отделить от отсутствующего
calculation; successful fallback не маскирует pending/failed inference.

## 8. Завершить этапы и пересверить зависимости

После каждого этапа: diff scope, профильные tests и актуальный boundary contract.
После изменения main/открытого PR: новые heads, текстовый merge-tree и semantic
review. При изменении общей области проверить временное совокупное объединение
с релевантными PR, а не только чистые пары. Открытый #44 сейчас меняет README;
его требования сравнить, плановые документы не объявлять API реализацией.

Перед push выполнить полный порядок из W12.8 основного плана и убедиться:

- Новый CTest включён в CMake, новый native suite явно в cpp-pybind.
- Fixture validation покрывает новые JSON, frontend syntax/build включает modules.
- В реальном Compose Scenario/W12 E2E выполнены, не skipped; PostgreSQL extensions,
  migrations, seed, image contents, bootstrap/restart сохранены.
- В отчёте три пункта №2 отдельно от командного checkpoint. Записаны SHA,
  artifact/context identities, команды/exit codes, skipped и причины.
- Сквозной demo: hazard → настоящий prediction → Explanation API/Risk Factors →
  native safest → diagnostics → block traversed edge → detour, baseline независим.
- Для полного checkpoint принята final-модель №3 на поддерживаемом domain;
  synthetic fixture и storage double не заменяют этот шаг. При неготовности
  зависимости точно перечислить незакрытые gates, продолжая независимую работу.

Один W12 PR, review №3 для native/context и №1 для UI. Проверить CI точного
head против актуального main; замечания исправлять с регрессией и новым прогоном.
Планирование не требует запускать сейчас C++/DB tests или публиковать изменения.
