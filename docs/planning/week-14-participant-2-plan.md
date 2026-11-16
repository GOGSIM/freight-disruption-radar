# W14 — участник №2: план и выполненные этапы

Задача: [#54](https://github.com/GOGSIM/freight-disruption-radar/issues/54).
Ветка: `konash/week-14-participant-2-routing-regression`, создана отдельно от
`main` `c96ed7eeb0a85027b77221386327748063360a42` 16 ноября 2026.
После ревью синхронизирована обычным merge с main
`bf2378c602c6ec1fea4827a89ec1e8815440aa93`, без переписывания истории.
Подробный исходный план сохранён в
[08599c0](https://github.com/GOGSIM/freight-disruption-radar/blob/08599c0b66ec34e16eece73a346f00e6fcc69167/docs/planning/week-14-participant-2-plan.md).
Этот документ фиксирует его актуализацию при исполнении; результаты — в
[отчёте](week-14-participant-2-report.md).

## Соответствие методичке

Основание: [README, раздел Week 14, №2 и DoD](../../README.md).

| Требование | Исполнение | Приёмка |
|---|---|---|
| Full Catch2 suite | Свежая Release-сборка, существующий единый test target, два новых независимых oracle cases | Непустой CTest discovery и полный CTest без фильтра; все 57 Catch2 cases и четыре остальных проверки |
| One-way/unreachable/blocked/scenario | Сохранить directed/scenario/stability/target-set suites; добавить seeded directed oracle и API checkpoint | Directed continuity, optimum, no-exit, independent baseline, blocked > manual > model > base, explicit zero |
| A*=Dijkstra invariant | Проверять оба physical поиска против независимого Floyd–Warshall; risk-aware objective отдельно | Совпадение status/optimum; проверка каждого пути и метрик; не требовать одинаковых ties/expanded count |
| Routing UI tests | Существующие zero/reset/race/version suites + 12 новых failure-after-success cases | Полный Node suite, build/typecheck/lint; реальный restore payload принимает production UI validator |
| Regression green, clean restore proven | Отдельный routing consumer CI gate по изолированному протоколу №3 #55 | Новая пустая target DB, pg_dump/restore, тот же artifact/native/graph, четыре сохранённых ML-aware пары и объяснения без нового inference |

## Актуализированные зависимости

- Наши W12 #47 и W13 #49 уже в main. Повторно переносить их коммиты не требуется.
- W13 №3 #52 с profiling-исправлениями тоже в main. Production routing kernel,
  REST schemas и UI этой неделей не меняются.
- #53 `c530aac` объединён в main как `bf2378c`. Других открытых PR участников
  при повторной проверке 16 ноября нет; единственный открытый — наш #56.
- #55 закрыт объединением в прежнюю базовую ветку #52, а не в main.
  Наличие его отдельного migration/restore job в main не предполагается.
  Наш ML-aware routing consumer gate работает самостоятельно по тому же
  изолированному протоколу; production backup service/миграции не добавляются.
- Реальные Houston export/features и matching artifact остаются отдельным
  научным integration gate W12. Синтетическая W14-проверка их не заменяет.

## Порядок исполнения и границы

1. Сохранить пользовательский checkout; новый worktree/ветка от свежего main.
   Получать только main и текущие открытые PR, без prune/закрытых heads.
2. Инвентаризировать existing native/API/UI cases. Добавлять только пробелы,
   сохранить signed int64, нулевую geometry=null, обратные shapes, default lambda,
   baseline при unreachable и защиту от устаревших ответов.
3. Добавить независимый seeded oracle: 24 семени, три overlay режима, семь
   sources, singleton/multiple targets, missing/coincident/antimeridian coordinates.
   Риски float32; distance/objective abs=1e-6, rel=1e-9; risk abs=1e-7.
   Последовательность mt19937 draws явно задана и переносима между компиляторами.
4. Добавить 12 UI regressions для load/apply после успешного paired результата:
   404/409/422/503/network/malformed. Проверять очистку geometry/diagnostics/result ID.
5. Реализовать routing checkpoint capture/verify. Source создаёт четыре ML-aware
   сценария; target читает сохранённые результаты и объяснения, проверяет hashes,
   publication counts и повторяет base-only forward/reverse/zero/invalid/EU guards.
   Подмена identity или сохранённого payload должна завершать проверку ошибкой.
   Эталоном служит полная edge.geometry из immutable CSV snapshot. И roads feature,
   каждый segment и собранную полную линию сверять напрямую с этим эталоном;
   направление задают from/to nodes. Допуск abs=1e-7 не накапливается через API. Совместная
   подмена roads/segments/full route должна отклоняться. Valid interior fixtures
   задавать в отдельном временном CSV, а не только в сетевых ответах.
6. Использовать disposable Compose projects source/target. До dropdb подтвердить
   готовность и отсутствие analytics в target; создать DB из template0. Restore
   выполняется с exit-on-error, target API запускается без bootstrap/reseed.
   Пользовательские БД и volumes не затрагиваются. Dump/секреты не коммитятся.
7. Сохранить восемь jobs bootstrap-ci; новый consumer test включить в cpp-pybind,
   restore вынести в additive workflow, чтобы сохранить весь gate #55 при merge.
8. Проверить main, оба PR и последовательное общее дерево с настоящими parents;
   проверить сохранность jobs/CMake/native/UI/contracts и тесты общего дерева.
9. После локальных проверок — отдельный PR №2. Дождаться всех exact-head CI jobs,
   проверить restore logs/artifact, обновить PR фактическими доказательствами.

Production DB constraints, индексы, ETL и ML reproducibility принадлежат №1/№3;
эта ветка добавляет routing regressions и проверку потребителя. Новых алгоритмов,
endpoints и крупных features после W12 freeze не вводится.
