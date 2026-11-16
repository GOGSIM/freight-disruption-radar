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
- Полный pytest с native/ML: **371 passed, 91 skipped, 44 subtests passed**.
  Пропуски требуют DATABASE_URL/disposable DB; они не считаются пройденными.
- Новый checkpoint test: capture/verify через настоящий FastAPI и новый native;
  storage/model/explanation doubles явно ограничены unit boundary. Verify
  запрещено вызывать predict; чужая identity и изменённый saved pair отвергаются.
- Полный frontend suite: **160/160**, включая 12 новых случаев.
- Production frontend build, typecheck, lint, Ruff и workflow YAML проходят.

После последнего расширения checkpoint отдельно повторён затронутый consumer
test; после уточнения порядка random draws повторён полный CTest.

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

Это additive routing consumer к протоколу №3 #55; общий migrations/ETL/ML restore
gate #55 сохраняется. Восемь jobs bootstrap-ci не удаляются и не ослабляются.
Новый standalone workflow не добавляет competing backup service или DDL.

## Совместимость и статус

Перед публикацией проверены main, открытые #53
`8e6233ab39ebc080150b4b1c064a1da40d9f7400` и #55
`95a59130e473090ac4863f529d267b853f02d531`. Обычный merge-tree W14↔main и
W14↔#53 чистый. W14↔#55 выявляет **уже существующий main↔#55 add/add conflict**
в `ml/tests/test_week13_batch.py`: #52 объединён squash, а #55 всё ещё stacked
на его старой ветке. Этот файл W14 №2 не меняет. Требуется обновить/retarget #55
от main; утверждать, что все raw heads сейчас объединяются без конфликтов, нельзя.

Во временном общем дереве разрешён только этот унаследованный конфликт:
подтверждено полное совпадение main-файла с base #55 `d977cec`, сохранены все
прежние AST statements и новый test #55. Иные конфликтные файлы отсутствуют.
После разрешения объединение имеет настоящие parents; выполнены **379 pytest
passed, 91 skipped, 44 subtests**, **160 frontend passed**. C++/frontend/
backend-app/contracts subtrees совпадают с нашей проверенной веткой; девять jobs
общего bootstrap-ci, включая restore #55, и отдельный routing job сохранены.
Peer commits и разрешение его конфликта в нашу ветку не переносятся;
main и пользовательские checkout/volumes не изменяются.

Exact-head CI, итоговые проверенные SHA и hashes restore artifact будут
приведены в описании W14 PR после фактического прогона. До зелёного restore job
общий DoD не объявляется завершённым. Историческая исходная база плана обновлена:
наши #47/#49 и №3 #52 уже в main; открыты только #53/#55.

Реальные Houston held-out features/export и соответствующий trusted artifact
по-прежнему отдельный незакрытый gate W12. Эти regression/restore proofs относятся
к синтетическому dev-mini и существующим pinned routing fixtures.
