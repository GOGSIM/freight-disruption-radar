# Week 16 — участник №2: router freeze, final benchmark, demonstration

Исходный план: 18 ноября 2026, Europe/Moscow. Реализация начата 20 ноября;
повторный аудит A и условия component candidate приведены в разделе 12.
Исходный документ находится в независимой ветке `konash/plan-week-16-participant-2`
от main `124cc7443d22cdcff2737bf78d61e076d92f6eb7`.
Ветка реализации: `konash/week-16-participant-2-router-freeze`, создана от
обновлённого main `a903d20`; до принятия W15 это component candidate (§12).

## 1. Методичка и матрица приёмки

Источник — [README, Week 16](../../README.md), №2 и Final DoD;
правила — [CONTRIBUTING](../../CONTRIBUTING.md). Ориентир №2 — 8 часов,
без ожидания чужих review, release asset, установки инфраструктуры и данных.

| Требование №2 | Что выполнить | Проверяемый результат |
|---|---|---|
| Router freeze | Зафиксировать принятую версию core/pybind/adapter/contracts/inputs и разрешённую конфигурацию | Freeze inventory с commit/tree/hash и условиями повторной проверки |
| Final benchmark | Новые измерения финального кандидата, dev-mini и полного EU v2, обе очередности | Raw samples, независимо пересчитанные median/P95/expanded/memory, точная среда |
| Shortest/safe/scenario demonstration | Репетиция штатного UI/API/native/DB на закреплённом snapshot | Протокол, UUID/graph/model/batch, реальные HTTP, браузерные артефакты и контроль restore |

Final DoD относится ко всей команде. Не присваивать работу №1/№3:

| Общий пункт | Вклад №2 | Владелец общей приёмки / условие |
|---|---|---|
| v1.0.0-rc1 / v1.0.0 | Проверить routing-кандидат и передать точную идентичность | №3 выпускает tag после согласованного review; этот план tag не создаёт |
| Clean Docker startup | Пройти routing/Scenario из свежего клона на фактическом кандидате | №3 orchestration/источники; №1 DB/data readiness |
| Green CI | Сохранить и дождаться всех jobs на опубликованном head | Каждый владелец исправляет свой gate; skip не превращается в pass |
| Demo snapshot | Закрепить graph/request/model/batch context и не подменять данные | №1 семантика, №3 доставка snapshot/artifact |
| Backup | Проверить routing pairs, CSV geometry и immutable reads после restore | №1/№3 создают/восстанавливают backup; №2 проверяет потребителя |
| Full rehearsal | Показать shortest/safest/scenario и ограничения | Совместный прогон; второй исполнитель/ручная доступность отмечаются фактически |

## 2. Аудит A перед планом — фактическая исходная точка

Main и все открытые PR повторно получены 18 ноября после завершения W15 №2.
Закрытые/удалённые heads не получались, prune не использовался.

| Объект | Версия | Статус для W16 |
|---|---|---|
| main | `124cc7443d22cdcff2737bf78d61e076d92f6eb7` | W14 №1/№2 уже объединены, W15 ещё не принят |
| #58, W15 №1 | `788a1ae8d4b373f94bb83d94787dc614874d7dd1` | Linux DB/docs CI зелёный; подтверждён Windows P2 exporter |
| #59, W15 №3 | `49861be323e753f60d867133a4f2bfaf7e23f515` | P1: недоступен release archive, clean W15 bootstrap не доказан |
| #61, наша W15 | `f7ffca63861467b988f5bfa64cf1878b4e97101d` | Код/документация готовы, exact-head CI 10/10; review/merge открыты |

Наша W15 ↔ main / #58 / #59: обычные трёхсторонние объединения чистые.
Временное общее runtime-дерево после последнего UX fix тоже чистое;
frontend 169/169. Python/ML дерево не менялось с совместного прогона
405 passed / 113 skipped / 44 subtests. Это исторический baseline, не результаты W16.

W15 evidence: [PR #61](https://github.com/GOGSIM/freight-disruption-radar/pull/61),
[bootstrap 8/8](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/44215121521),
[browser + routing restore](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/44215121494),
[DB restore](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/44215121470).
Скачанные browser JSON/PNG и четыре пары по полному CSV oracle проверены;
capture/restore counts: 11 batches / 66 predictions / 8 results.

Замечания: [#58 UTF-8 P2](https://github.com/GOGSIM/freight-disruption-radar/pull/58#pullrequestreview-5949453267),
[#59 archive P1](https://github.com/GOGSIM/freight-disruption-radar/pull/59#pullrequestreview-5949050739).
Доступность release повторно проверена через подключённый API: 404.

Перед реализацией этот snapshot обязательно обновить. Зелёный PR не равен merge;
squash в main не переносит автоматически ветку и историю старого кандидата.

## 3. Границы, старт и возможные проблемы

№2 отвечает за router freeze, benchmark и routing/Scenario демонстрацию.
№1 — DB freeze, SQL/PostGIS demo и общую map analytics; №3 — Backend/ML freeze,
smoke, release tag и clean Docker startup. Общий Risk Factors/registry UI,
новые модели, DDL и orchestration в работу №2 не включать.

Перед кодом:

1. Принять W15 #61 и необходимые командные изменения в актуальный main либо
   зафиксировать конкретный открытый gate. Не копировать peer commits в свою ветку.
2. Проверить новые remarks #61. Подтверждённые W15 ошибки исправлять в W15,
   пока PR открыт; не скрывать их в W16 freeze-документе.
3. Закрыть #58 portability: explicit UTF-8 read/write/check. Linux-only pass
   не доказывает документированный Windows workflow без скрытого PYTHONUTF8.
4. Закрыть #59 доставку asset с SHA/размером и actual clean-runner rehearsal.
   Наличие workflow_dispatch и обычного bootstrap-ci не доказывает этот путь.
5. Уточнить release scope и snapshot с №1/№3. Реальная Houston ML scientific
   acceptance и EU ML остаются отдельными условиями; их нельзя закрыть текстом.
6. Создать Issue W16 №2 с матрицей §1; реализационную ветку — от свежего main,
   с `--no-track`, без force push. Сохранить пользовательские checkout/volumes.

Если W15 ещё не принят, разрешены инвентаризация и подготовка проверок в
изолированном временном дереве. Финальный router freeze и release acceptance
не объявлять до принятого общего кандидата. Нельзя заменить полный запуск
открытием mock/preview или личным worktree с готовыми dependencies.

Порядок исполнения для агента: A/B → пробная D и targeted correctness из E →
окончательные runtime fixes → C на чистом commit → полный E → F/G. Если после
C обнаружится новый runtime defect, сначала regression/fix, затем снова C и
affected E. Документ/публикация raw без runtime delta не требуют новых timings.

## 4. Этап A — preflight и согласование кандидата, 0,75 ч

Сохранить точные SHA main/open heads, target/base, paths, unresolved comments,
reviews и CI каждого PR. Прочитать актуальные README W16/Final DoD,
CONTRIBUTING и AGENTS.md, если появятся. Записать:

- ОС/архитектуру, Python 3.11–3.13, Node 24, CMake ≥3.25, C++20 compiler/generator;
- источник Python/deps и настоящий native output path; import/capabilities;
- accepted graph manifests/CSV/turn-state/control-cases и model artifact identity;
- отдельный disposable Compose project и согласованные свободные порты;
- какие shared gates закрыты, кто владелец оставшихся и чего не хватает.

Не устанавливать Docker без отдельной необходимости. Если его локально нет,
продолжать доступные проверки и использовать свежую CI среду для реальных
Compose/browser/DB checks, явно указав место выполнения.

## 5. Этап B — router freeze inventory, 1 ч

Результат — `docs/routing/router-freeze.md`, без нового публичного API.

1. Зафиксировать commit кандидата и Git tree/blob hashes для core/include,
   pybind/CMake, Python routing/diagnostics adapters, Scenario controller,
   route/overlay/loader/diagnostic contracts и OpenAPI.
2. Зафиксировать manifest/nodes/edges/turn-state/cases SHA, data_pack,
   graph_version/network_release_id и фактический размер каждого поддержанного
   графа. Signed int64 NodeId/EdgeId остаются каноническими REST строками.
3. Для каждой сборочной платформы записать compiler/version, generator,
   Release/configuration/NDEBUG, Python ABI, native SHA и dependency lock hashes.
   Linux и Windows binaries не обязаны иметь одинаковый SHA; сравнивать свою
   платформу и одинаковые inputs, не склеивать разные ОС в один baseline.
4. Проверить фактический production physical default — Dijkstra. A* остаётся
   доступным алгоритмом; benchmark не разрешает молча менять default.
5. Подтвердить request-owned risks/overlays, const search и отсутствие мутации
   shared graph; Graph construction mutators не выдавать за runtime edits.
6. Зафиксировать effective priority blocked → manual, включая 0 → model → base,
   target sets, zero/null geometry и правила saved result/context identity.
7. Записать freeze exceptions: только воспроизведённые correctness/startup
   defects. Любой такой fix отзывает затронутую приёмку, требует regression,
   минимального diff, нового review и affected checks. После native/config/input/
   driver изменений повторить final benchmark; docs-only не фальсифицирует revision.

Не добавлять новый routing алгоритм, CSR/adjacency refactor, dynamic graph,
registry/explanation feature, EU ML или физическую EU road-closure семантику.
Не переписывать lockfiles/Compose/migrations ради freeze inventory.

## 6. Этап C — final benchmark, 1,5 ч

Переиспользовать `scripts/benchmark_router.py` и принятые W13/W15 методики.
Сначала закончить runtime fixes и correctness, затем чистый measured commit.

1. Fresh optimized native, BUILD_TESTING=ON, непустой CTest; проверить реальный
   module.__file__, build_metadata, compiler и NDEBUG. Старый copied PYD/SO не
   считать новой сборкой. Windows GCC требует рабочие Python library/DLL paths.
2. Dev-mini — sanity; основной набор — полный pinned EU v2, сейчас 148844 states /
   162787 directed transitions, шесть направлений из control-routes.json.
   Повторно сверить counts/identity; sample 25 nodes не подменяет этот граф.
3. Три warmups, 30 samples, обе очередности dijkstra-first/astar-first.
   Workers изолированы и последовательны; локальные builds/tests/train не
   выполняются параллельно с измерениями.
4. Для каждой sample вне timing проверить status, physical optimum, легальную
   направленную цепочку и метрики. Equal optima не требуют одинаковых edge lists.
5. Сохранить все samples, build/OS/Python, binary/driver/input hashes, counts,
   identities, execution order и memory phases в `week16-*.json`.
6. Независимо пересчитать median и P95 nearest rank ceil(0.95*n), expanded ratios
   и memory units. Перед commit нормализовать JSON в LF и пересчитать SHA именно
   опубликованных Git bytes. Git identity в Windows получать как UTF-8; None/dirty
   revision в финальном отчёте не принимать.
7. Timing = pybind call + native search + conversion; parsing/IO/audit вне.
   PeakWorkingSetSize/ru_maxrss — whole-process peak, включая Python/NumPy/CSV/
   audit/native/results. High-water delta не равна live allocation/adjacency memory.
8. Before=Dijkstra/after=A* на одинаковых inputs; это не revision speedup.
   Не обещать ускорение каждого запроса и memory improvement из нулевой delta.
   Не вводить hardware-dependent SLA thresholds в GitHub.

Артефакты: `docs/benchmarks/week-16-router.md` и отдельные
`docs/benchmarks/results/week16-eu-dijkstra-first.json`,
`week16-eu-astar-first.json`, `week16-dev-mini.json`.
W13/W15 evidence не перезаписывать и не переименовывать в final W16 run.
Measured code commit и последующий evidence/docs commit указывать раздельно.

## 7. Этап D — shortest / safest / scenario demo, 1,5 ч

Использовать настоящий Scenario Workspace из W15 и реальный API/native/PostGIS,
без transport interception. Повторно использовать W15 browser harness, не писать
второй bootstrap. Для source/target проекта соблюдать правильные ports/Origins.

| Демонстрация | Проверка / пояснение |
|---|---|
| dev-mini 1 → 6 | Physical shortest 101,103,105; при принятом synthetic context/lambda 2 safest 107,109,111 |
| Reverse 6 → 1 | Самостоятельные directed IDs 106,104,102; не reversal списка 101,103,105 |
| Block 103 | Сценарный shortest обходит закрытое ребро; baseline неизменен |
| Manual 0 на 103 | Ноль/source=scenario сохраняются в physical trace; safest не обязан выбрать это ребро из-за рисков соседей |
| Manual 0 на 101/103/105 | Явно нулевой риск всей короткой цепочки; safest выбирает 3000 m при том же baseline context |
| Block 101 и 107 | Scenario unreachable, baseline доступен, scenario shape отсутствует |
| Lambda 0 | Значение не теряется; physical objective при тех же блокировках |
| 1 → 1 | Distance/risk zero, edges=[], geometry=null; без выдуманной точки |
| Saved result GET | Тот же result UUID/response/graph/model/batch, чтение без inference |
| Workspace URL reload | Новый расчёт и result UUID при сохранённом scenario; это не immutable result read |
| Error/context drift | 404/409/422/503/network различаются; старые comparison/trace/result IDs очищаются |
| Keyboard / widths | Переключение EdgeId сразу обновляет controls; reset focus, live status, 320/768/1280 и table scroll |
| Houston / EU roads | Закреплённые road controls; EU shortest/transition blocks, без US overlays и EU ML |

Записать request и реальные UUID/graph/model/batch, не копировать вероятности
старого artifact как универсальный golden. Частичная model coverage сохраняет
base fallback; не выдавать все detour scores за модельные вероятности. Lineage
incomplete / explanation unavailable должны оставаться видимыми. Risk score не
является денежным ущербом, наблюдённой задержкой или гарантией безопасности.

На disposable volume повторить bootstrap/restart и прочитать старый результат.
Отдельно пройти W14 template0 restore, полный immutable CSV geometry oracle для
roads/segments/full route и matching explanation identity. Restart не заменяет
restore. Не удалять пользовательские volumes и не запускать DB-negative fixtures
на рабочей БД. Dump/model/raw sources не коммитить в Git.

## 8. Этап E — release candidate validation, 1,75 ч

Все команды должны останавливаться после ошибки: Bash set -euo pipefail;
PowerShell LASTEXITCODE/исключение. До dependent commands проверить uv/compiler.

- Full fresh CTest без фильтра; discovery не пустой, import smoke реального module.
- Native/API/scenario/diagnostic/W12/W13 suites; полный pytest с доступными deps.
  W14 checkpoint/geometry oracle не ослаблять; DB skips перечислять отдельно.
- Frontend build/typecheck/lint/test, включая immediate edge-input regression,
  manual zero, cancellation/stale errors и source-existence gate MapLibre.
- Все current required GitHub jobs и steps сохранить. Browser gate — pinned
  Ubuntu24.04 + Playwright1.56.1, пока они совместимы; смену среды сначала проверить.
- На точном published head дождаться bootstrap, DB и routing restore/browser.
  Скачать артефакты, проверить ZIP/JSON hashes, traces и PNG; зелёный badge сам
  по себе не заменяет содержание evidence.
- Новый W16 browser/restore proof должен иметь новый CI run/head/artifact ID.
  Прежние W15 ZIP используются как исторический baseline, а не как новый запуск.
- Повторить clean-clone от именно опубликованного кандидата без личных .env,
  dependencies, native binaries, artifacts или старой БД. Общий №3 bootstrap и
  EU archive проверять отдельно от обычного synthetic README Compose пути.

Чистый CI checkout/Compose является воспроизводимым engineering proof.
Не заявлять локальную PostGIS, ручную screen-reader проверку или второго
исполнителя, если их фактически не было. Сверить точные claims release с №1/№3.

## 9. Этап F — handoff, 0,75 ч

`docs/planning/week-16-participant-2-report.md` должен содержать матрицу §1,
freeze identities, команды/среду, measured/evidence commits, raw/hash/tables,
test pass/skip, точные CI URLs, browser/restore artifacts и demo protocol.

В `docs/routing/release-rehearsal.md` — краткий порядок живой защиты и ожидаемые
наблюдения; не копия длинного README и не обещание несуществующего EU ML.
Передать №3 routing sign-off для конкретного кандидата, а не бессрочное approval
любой будущей ветки. Tag создаёт №3 только после общего решения. После tag
сверить, что его commit действительно соответствует проверенному дереву;
не перемещать tag и не делать release/main merge самостоятельно.

Откат означает возврат к последнему согласованному кандидату и проверенному
backup по командному протоколу. Не выполнять force push, reset чужих checkout,
удаление remote branches или пользовательской БД.

## 10. Этап G — повторный аудит B, 0,75 ч

1. Заново получить inventory открытых PR, затем fetch только main и их heads.
   Проверить base/target, SHA и новые remarks; закрытые/удалённые ветки не трогать.
2. Обычный merge-tree W16↔main и W16↔каждый peer, затем последовательное общее
   дерево с настоящими parents. GitHub mergeable/список paths недостаточны.
3. Проверить сохранность contracts, graph/model/batch identities, CI jobs/steps,
   Docker packaging и UI assets. На runtime пересечениях запустить impacted suites.
4. При обновлении main/peer head разобрать delta, повторить affected checks;
   native/config/input/driver delta также отзывает final performance evidence.
5. Ещё раз пройти все три пункта №2 и шесть общих Final DoD с отдельными владельцами.
   Для каждого указать pass/open/skip и конкретную причину; не ставить общий pass
   при недоступном snapshot/backup или незавершённой полной репетиции.
6. После локальных проверок и merge-аудита опубликовать отдельный W16 PR, затем
   дождаться exact-head green CI, ещё раз проверить heads и получить required
   review. Новые findings комментировать
   на актуальной diff-строке с точным SHA; старые исправленные не дублировать.

### Повторная проверка самого плана

После записи документа проверить links, только один changed docs path, обычные
трёхсторонние объединения с main/#58/#59/#61 и общее дерево. Runtime должен
байтово совпадать с исходными ветками; ради Markdown повторять tests не нужно.
Результат этого аудита записывается после фактической проверки ниже.

Проверка B выполнена 18 ноября 2026. Сверка с методичкой повторена: три пункта
№2 и все шесть Final DoD имеют результат, владельца и условие приёмки. Порядок
исправлен так, чтобы финальные measurements выполнялись после runtime fixes;
PR создаётся перед ожиданием PR-triggered CI, а не после него.

| Проверка готового плана | Результат |
|---|---|
| Main и heads | Те же `124cc744`, #58 `788a1ae`, #59 `49861be`, #61 `f7ffca6` |
| План ↔ main / каждый открытый PR | Все обычные merge-tree чистые |
| Последовательное общее дерево | Чистое, actual parents; peer commits в ветку плана не включены |
| Runtime/contracts/workflows в общем дереве | Байтово совпадают с объединённой исходной базой без плана |
| Изменения документа | Один новый Markdown; локальные links и diff-check проходят |
| Открытые gates | Windows UTF-8 #58, asset/clean bootstrap #59, W15 review/merge и отдельная real-ML acceptance явно сохранены |

После этой записи повторно проверяется окончательный staged-документ.
Локальное воспроизводимое evidence сохранено в ignored `build/plan-audits/`.
Это совместимость данного плана на указанных heads, не приёмка будущего W16 кода.

## 11. Условие завершения

Результат W16 №2: принятый router freeze inventory, fresh final benchmark и
проверенная shortest/safest/scenario demonstration с handoff. Общий релиз готов
только при закрытых командных Final DoD. Если внешний gate остаётся открытым,
свои документы/tests закончить и точно назвать владельца/ресурс; готовность
всей системы не утверждать.

Разделы 2 и 10 сохраняют историческую проверку плана 18 ноября, а не приёмку
ещё не реализованного на тот момент W16.

## 12. Аудит A перед реализацией — 20 ноября 2026

Issue [#62](https://github.com/GOGSIM/freight-disruption-radar/issues/62).
Свежая независимая ветка `konash/week-16-participant-2-router-freeze` от main
`a903d20d7c25d34fb6e56ebe5cc21d30d94706ee`. Открыты #59
`ebe45248244d8e2e6e62926330c27721b390127d` и #61
`afb17860e099cb24159608347fc55a3a3dc5bae9`; unresolved remarks нет.
Начальные обычные main↔оба PR и PR↔PR чистые; фактический W16 diff повторно
проверяется в финальном аудите. Закрытые refs не получались, prune не выполнялся.

Повторно прочитаны README W16/Final DoD и CONTRIBUTING: три пункта №2 и шесть
общих условий по-прежнему покрыты матрицей §1. Изменения условий с 18 ноября:

- #58 принят, Windows UTF-8 исправлен и проверяется отдельным CI job.
- Asset #59 опубликован, checksum/размер и exact-head clean/repeat проверены;
  старый archive P1 закрыт. Сам #59 пока не merged.
- В #61 исправлены метры 1000/1004 и пройдены 12 CI jobs; сам #61 пока не merged.
- Финальный командный release/freeze ещё нельзя объявлять принятым. W16
  публикует component candidate с явными pending integrations и draft handoff.

Уточнения реализации для предотвращения проблем:

1. Read-only freeze checker фиксирует router implementation, routing/diagnostic
   contracts, input manifests/CSV/archive, loader/benchmark и controller semantics.
   W15 presentation и новый #59 point-picking остаются зависимостями общей
   репетиции. Их коммиты в W16 не копируются. Core fingerprint должен совпасть
   в main и временном общем дереве с обоими PR.
2. Default check проверяет целостность component candidate. Отдельный strict
   integration check обязан отклонять manifest с pending W15; зелёный integrity
   gate не выдаётся за разрешение release/tag.
3. W16 API demonstration добавляется после существующего W14 empty-restore
   verification: переиспользует его controls/CSV oracle/immutable reads и проверяет
   две дополнительные пары block-103/manual-zero-103. Новый bootstrap не создаётся.
   Новые результаты демонстрации публикуются после проверки старого backup;
   старые checkpoint counts не сравниваются с намеренными новыми writes.
4. Core, API, DDL, ML, Compose и lockfiles не меняются. Новые checks добавляются
   отдельно от строк #61 browser/artifact и от #59 frontend paths, затем реальные
   трёхсторонние объединения проверяются снова.
5. Нет локальной Docker/PostGIS: свежие native build/benchmark выполняются
   локально, persisted/API и restore подтверждаются новым exact-head CI. Browser
   acceptance W15 остаётся зависимостью до принятого общего кандидата; прошлый
   W15 artifact не переименовывается в новый W16 browser run.

Реализация остаётся в scope №2. Shared freeze/tag/scientific ML acceptance и
ручная/вторая репетиция сохраняют своих владельцев. Кандидат можно полностью
подготовить и проверить сейчас; окончательное утверждение зависит от merge W15.

## 13. Уточнение после принятия #59 — 20 ноября 2026

Main `3719ae76f0c25089a953f6b848839e10fe28d495` содержит принятый #59.
Обе наши ветки синхронизируются с ним обычным merge; активная зависимость W16
теперь только #61. #59 больше не fetch-ится как PR ref. Его source/ETL/OpenAPI/
clean-start workflow сохраняются из main. Исторические §2/10/12 не описывают
текущие pending gates: новая инвентаризация и PR #63 содержат актуальный статус.

Замечание GOGSIM о воспроизведении W15 устраняется единым каталогом build/import/
benchmark и отдельным вариантом Release для multi-config. В W16 добавляется
явная такая же build sequence. Runtime, driver и input bytes не меняются;
повторять final timings и переписывать их measured commits оснований нет.
Изменённые команды проверяются короткими smoke-прогонами; повторные CI и
трёхсторонние объединения выполняются на текущих main/#61/#63.
