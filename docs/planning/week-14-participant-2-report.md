# W14 — участник №2: routing regression и restore consumer

Дата: 16 ноября 2026. Задача: [#54](https://github.com/GOGSIM/freight-disruption-radar/issues/54).
Ветка: `konash/week-14-participant-2-routing-regression`.
База main: `c96ed7eeb0a85027b77221386327748063360a42`.

## Изменения и матрица приёмки

| Методичка / риск регрессии | Файлы и проверяемый результат |
|---|---|
| Full Catch2 suite | `cpp-router/CMakeLists.txt`: сохранён единый target со всеми прежними sources, добавлен `tests/week14_oracle_test.cpp`. Discovery: 57 Catch2 + 3 benchmark + 1 pybind import = 61 CTest |
| One-way / unreachable | Existing `road_graph_test.cpp`, `dijkstra_test.cpp`, `stability_test.cpp` и новый oracle: directed arcs, изолированный узел, unreachable без metrics/path, same-node zero |
| Block / scenario | `scenario_test.cpp`, `scenario_overlay_test.cpp`, новый oracle: независимая обратная дуга, blocked выигрывает, manual zero сохраняется, partial model → base; concurrent overlays не изменяют общий graph |
| A*=Dijkstra | Оба physical поиска независимо сравниваются с Floyd–Warshall optimum. Проверяются edge identity, directed continuity, target membership, distance и risk metrics; при равных optima пути могут отличаться |
| Risk-aware objective | Отдельный Floyd–Warshall для sum(distance × (1 + λ × effective risk)), λ=0 и 2.5. Не заявляется отсутствующий risk-aware A* |
| IDs / target sets / numerical boundaries | Новые fixtures содержат signed int64 MIN/MAX, 0, -1 и parallel arcs. Existing `target_set_test.cpp`, `source_agnostic_test.cpp`, `stability_test.cpp` и boundary pytest сохраняют invalid/overflow/turn-state checks |
| UI failure после success | `frontend/tests/week14-routing.test.mjs`: load/apply × 404/409/422/503/network/malformed. Старые geometry/diagnostics/result ID очищаются, transport failure не становится unreachable; apply сохраняет baseline |
| UI zero / reset / race / selection | Полный existing `route-planner`, `road-map`, `scenario-workspace`, `risk-segments` suites; geometry=null, no stale late response, version mismatch, independent workspaces, selectable baseline при unreachable |
| Routing restore consumer | `scripts/verify_week14_routing.py`, `backend/tests/test_week14_routing_checkpoint.py`, `.github/workflows/week14-routing.yml`, `frontend/scripts/verify-week14-checkpoint.mjs`: сохранённые реальные API/native pairs после clean restore принимает UI validator |
| Независимая геометрия restore | `backend/tests/test_week14_routing_geometry.py`: вся форма roads и сегментов сверяется напрямую с edge.geometry из immutable CSV; направление и node IDs — с file snapshot; согласованная подмена всех API-слоёв отклоняется |

Production routing, schemas, UI, DDL и migrations не изменены. Исправление
алгоритма не потребовалось: новые независимые oracle и UI cases проходят.

## Oracle и локальные проверки

Фиксированы 24 семени mt19937 (`0x14A57A + seed`), три overlay режима,
семь источников и девять target sets на режим. Случайные draws выполняются
последовательно; используются integer modulo mappings, а не platform-dependent
uniform distributions. Два physical поиска дают 9072 path checks; risk-aware
при λ=0/2.5 — ещё 9072. Missing/coincident/antimeridian coordinates не нарушают
scaled Haversine. Допуски: distance/objective abs=1e-6, rel=1e-9; risk abs=1e-7
с учётом float32 inputs. Нет случайного wall-clock/expanded-node порога.

Окружение: Windows, Python 3.12, Node 24, GCC 16.1/UCRT, CMake/Ninja,
свежий Release native с BUILD_TESTING=ON; зависимости Python/ML установлены.
Локальные абсолютные пути/tool caches в репозиторий не включены.

- Полный CTest без фильтра: **61/61**; discovery непустой, оба W14 oracle найдены.
- Полный pytest с native/ML после правки ревью: **395 passed, 91 skipped, 44 subtests passed**.
  Пропуски требуют DATABASE_URL/disposable DB; они не считаются пройденными.
- Новый checkpoint test: capture/verify через настоящий FastAPI и новый native;
  storage/model/explanation doubles явно ограничены unit boundary. Verify
  запрещено вызывать predict; чужая identity и изменённый saved pair отвергаются.
- Geometry oracle: **24 passed без native/PostgreSQL**; вместе с API/native
  checkpoint — **25 passed**. Проверены все baseline/scenario × shortest/safest,
  all-zero forgery, неверная середина при корректных endpoints, обратный single
  segment, неправильные from/to IDs, stored reverse orientation без мутации,
  missing/duplicate/foreign roads и допустимый coordinate noise.
  Отдельный временный CSV содержит настоящие interior vertices; сетевые fixtures
  согласованы с ним. Три regressions подменяют одновременно roads/segments/full
  route при неизменном CSV. Ещё проверены reverse storage самого CSV и отсутствие
  накопления tolerance через roads, segments и полную линию. До исправления три coordinated forgery cases воспроизводимо
  падали с DID NOT RAISE; после исправления проходят.
- Полный frontend suite: **160/160**, включая 12 новых случаев.
- Production frontend build, typecheck, lint, Ruff и workflow YAML проходят.

После замечания GOGSIM повторён полный pytest. C++ и frontend subtrees побайтно
совпадают с первым проверенным W14 head; неизменные suites повторно не выдаются
за новый прогон. Ранее скачанный реальный CI checkpoint также проходит усиленную
проверку дороги; свежий clean restore обязателен в CI исправленного head.

## Протокол clean restore

Реальное восстановление выполняет job `week14-routing / routing-clean-restore`
на Ubuntu/GitHub, поскольку локальный Docker daemon недоступен.
Источник и получатель — только disposable проекты
`freight-w14-routing-source` / `freight-w14-routing-target`.

1. Source собирает свежий API/native image, применяет обычный bootstrap и
   trusted synthetic dev-mini artifact. Сохраняются forward/reverse/zero,
   invalid-node 422 и EU risk guard 503 controls.
2. Capture публикует четыре сценария: block107, manual zero101/103/105,
   no-exit101/107 и explicit λ=0 с manual103=1. Первые три используют server
   default λ=2. Baseline independent; ML-aware safest отличается от physical
   shortest; explicit zero и unreachable сохраняют правильную семантику.
3. Для каждой пары фиксируются scenario/result IDs, весь immutable saved response
   с directed segments/full geometry и объяснение **того же batch и route edge**.
   Полная edge.geometry из CSV snapshot независимо ориентируется по from/to nodes.
   Полученный roads feature, каждый segment и полная линия сравниваются напрямую
   со всеми координатами этого эталона. Сам snapshot не мутируется; обратное stored направление
   допускается. Допуск abs=1e-7 градуса применяется к CSV, не складывается между API
   слоями. Проверяются также segment node IDs и graph identity.
   Проверяется model/graph/batch/edge/probability; SHAP synthetic не выдаётся за
   real Houston acceptance. Diagnostics всё ещё честно содержит incomplete lineage.
4. Фиксируются SHA256 manifest/nodes/edges/model/metadata/native, native build
   metadata, roads payload и counts prediction_batches/risk_predictions/results.
   Checkpoint и pg_dump SHA печатаются в CI; checkpoint сохраняется artifact.
5. Source останавливается; у нового target подтверждаются готовность и отсутствие
   analytics tables. Только disposable DB пересоздаётся из template0, затем
   pg_restore выполняется с `--exit-on-error --no-owner --no-acl`.
6. Target API запускается из того же image без bootstrap/reseed. Verify сверяет
   identity/roads/counts, повторяет base-only controls, читает четыре saved pairs
   и объяснения без inference. Counts после чтения должны остаться прежними.
7. Production UI validator принимает эти же checkpoint payloads/overrides/roads.
   Проверка обязательна и не зависит от установленного local browser.

Это additive routing consumer по протоколу №3 #55. Его отдельный job не находится
в текущем main; данный gate не зависит от него. Восемь jobs bootstrap-ci сохранены.
Новый standalone workflow не добавляет competing backup service или DDL.

## Совместимость и статус

При повторной проверке 16 ноября main — `bf2378c602c6ec1fea4827a89ec1e8815440aa93`.
#53 объединён туда после нашего ревью `c530aac`. #55 закрыт merge в прежнюю
базовую ветку #52, а не в main. Других открытых PR для проверки нет; только #56.
Наша ветка синхронизирована с main обычным merge без конфликтов. Закрытые remote
heads не получались; main и пользовательские checkout/volumes не изменяются.

Исходный W14 head `7247fc5` прошёл 9/9 CI, включая фактический clean restore.
После первого P2 GOGSIM добавлена сверка segments с roads. Второе P2 выявило, что
roads само по себе тоже не является независимым oracle. Теперь capture и verify
используют полную CSV edge.geometry как единственный эталон для обоих API-слоёв.
Отдельный API/native regression подменяет одновременно checkpoint и серверный saved
response и требует отказа по геометрии; coordinated roads forgery проверяется
отдельными CSV regressions.

Новые exact-head CI и hashes restore artifact приведены в описании #56 после
фактического прогона исправления. Старые 379 тестов временного stack с #55 —
историческое доказательство в `7247fc5`, а не результат текущего main.

Реальные Houston held-out features/export и соответствующий trusted artifact
по-прежнему отдельный незакрытый gate W12. Эти regression/restore proofs относятся
к синтетическому dev-mini и существующим pinned routing fixtures.
