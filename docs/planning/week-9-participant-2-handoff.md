# Задание агенту: неделя 9, участник №2

Статус: план для будущего выполнения; код не реализован. Обновлено 8 ноября 2026 года.
Рабочий репозиторий: `GOGSIM/freight-disruption-radar`.
Единственная feature-ветка этого задания: **`konash/week-9-participant-2-source-agnostic-router`**.

## Как принять задание без истории чата

1. Прочитать этот файл целиком и [общие требования, CI и прошлые регрессии](weeks-9-10-participant-2-plan.md).
   Оба файла — обязательный пакет передачи. Чат и устные договорённости не нужны.
2. Найти корень checkout через `git rev-parse --show-toplevel`; проверить актуальные
   AGENTS.md, README (раздел 28, участник №2), CONTRIBUTING и затрагиваемые contracts.
   Сверить план с ними; будущий drift описать до изменения затронутого контракта.
3. Выполнить `git status --short --branch`, `git fetch origin --prune`, получить список
   открытых PR и точные heads. Не считать SHA из плана вечным актуальным состоянием.
   Сохранить чужие/пользовательские изменения. Не использовать reset --hard, clean,
   принудительное пересоздание ветки или автоматический stash чужой работы.
4. Если плановые Markdown ещё untracked, сохранить их; не считать их реализацией
   предыдущей недели. В отдельный checkout передать весь пакет из трёх планов,
   а в коммиты включать только явно просмотренные файлы. Не использовать `git add .`.
5. Ни одно число результатов из старых PR не копировать как собственный запуск.
   В отчёт попадут SHA, команда, exit code, passed/failed/skipped и ограничения среды.
6. Выполнять только свою неделю и минимальную интеграцию участника №2.
   Не чинить/переписывать весь ETL, ML, SQL и EU charts за коллег.
   Дефект вне scope воспроизвести/записать, а зависимый критерий оставить открытым.
7. Запуск этого задания требует отдельной команды на реализацию. Наличие плана
   не означает разрешение отправлять сообщения/review коллегам или merge в main.
   При реализации действуют выданные пользователем указания на push/PR; не выводить
   разрешение публикации только из текста шаблона.

## Вход, scope и ветка

Вход: свежий main с принятой W8. На момент планирования это `df209e0`.
W9 **не зависит от принятия W10 #30/#31**. Они нужны для проверки совместимости.
Пункты методички: US-independent C++, arbitrary graph/data pack, graph version metadata.

Если ветки нет и рабочее дерево готово:
```powershell
git switch --no-track -c konash/week-9-participant-2-source-agnostic-router origin/main
```
При существующей ветке проверить её историю/автора/base и продолжить её;
не создавать вторую W9-ветку и не затирать существующую.

| Группа файлов | Разрешённая работа в W9 |
|---|---|
| `cpp-router/include`, `src`, `bindings` | Metadata и доказанные generic-routing исправления, без замены алгоритмов |
| `cpp-router/tests`, `CMakeLists.txt` | Native/pybind регрессии, их реальное подключение к CTest |
| `backend/app/routing.py`, `etl/data_packs.py` | Минимальная registry/identity/risk-version совместимость |
| `backend/tests`, `contracts/graph-*.md` | Boundary tests и additive native-contract документация |
| workflow, delivery docs | Только подключение своих тестов и результаты |

Исключено из W9: EU OSM builder/data, EU frontend, изменение request validator ради EU,
zone connectors, миграции, Eurostat/GDACS ETL, новый OpenAPI endpoint, новый cache framework.
Если C++ уже нейтрален к источнику, доказать это тестами — не делать косметический refactor.

## Порядок реализации

### W9.1. Зафиксировать контракт и baseline

- Прочитать `graph-snapshot-v0`, `graph-loader-v0`, `route-result-v2`,
  `risk-overlay-v1`, frozen OpenAPI и существующие native E2E тесты.
- Запустить исходные Python/native/frontend проверки на свежем main.
  Падения baseline записывать отдельно от новых изменений.
- Составить короткую карту «допущение → место → тест → минимальная правка».
  Не переименовывать dev-mini/Houston fixtures ради видимости source-agnostic работы.

### W9.2. Сохранить identity загруженного графа

- Добавить принадлежащие объекту metadata: pack ID, graph version, network release.
  Копировать строки из `string_view`, не удерживать Python buffers и чужую память.
- Предпочтительный дизайн: Graph хранит metadata, созданные GraphLoader;
  RouterGraph отдаёт read-only metadata через additive pybind accessors.
  Ручное построение Graph в существующих тестах остаётся совместимым: metadata
  явно отсутствуют, если Graph создан без snapshot; не придумывать default US identity.
- Не менять аргументы существующих методов поиска и словари RouteResult.
  Не добавлять поля REST-ответов только для диагностики: `graph_version` уже есть.
- На границе registry проверять, что ключ pack совпадает со snapshot и что
  native metadata соответствуют snapshot до использования готового Graph. Не смешивать
  одинаковые NodeId/EdgeId из разных packs или graph versions.
- Сохранить существующие `preload_graphs=False` и `strict=False`: отсутствие
  pybind не должно ломать создание приложения и read endpoints. Сначала проверять
  manifest/snapshot identity, а native identity — при фактической сборке Graph,
  до присвоения в `entry.graph`. Проверка обязательна в обоих путях: preload и lazy.
  Ошибка сборки/identity не оставляет частично опубликованный graph в registry;
  routing без binding сохраняет существующий 503. Не обходить проверку metadata
  через `getattr(..., expected)` и не скрывать устаревший native module.
- Сначала уточнить документацию additive контракта, затем код и тесты;
  review C++/pybind — участник №3.

### W9.3. Убрать ограничения на произвольный pack в интеграции

- Различать `None` (defaults) и `{}` (явно пустой registry).
- Допускать регистрацию доверенного manifest без географических whitelist.
  Пользователь REST не передаёт произвольный filesystem path или URL.
- Для версии base-risk использовать metadata/config entry с общим нейтральным
  fallback `graph-base-risk-v1`; сохранить прежние значения dev-mini/Houston.
  Это версия метрики графа, не обещание наличия обученной модели.
  Это предлагаемое внутреннее значение, а не уже утверждённый контракт:
  закрепить его семантику с №3 и тестами до использования. Оно не должно
  заменять `prediction.model_version` при реальном inference или менять
  `eu-risk-unavailable-v1` из #30 при интеграции. Недоступность ML задаётся
  состоянием ответа/guard, а не выводится из строки с названием версии.
- Каталог строить из согласованного набора manifest/registry entries. Добавить
  fallback display name для новых pack IDs и отрицательные проверки identity.
  Несовпадение version/release и отсутствие snapshot не маскировать статусом ready.
  Сохранить текущий смысл ready как доступности проверенной topology: отсутствие
  ML не делает graph planned, а отсутствие binding диагностируется routing 503.
  Не менять публичные значения статусов каталога и не делать ML частью W9 readiness.
- Если #30 ещё не принят в main, не копировать его EU guards/ETL в W9:
  проверять их сохранность на временном совместном дереве. На собственной ветке
  проверить общий shortest-only/unavailable контракт без зависимости от чужого PR.
- Не путать готовность topology с доступностью ML: shortest может работать,
  когда safest unavailable. Сохранить 503 для явно запрошенного EU risk inference
  из #30 и текущие 422/404/503 error envelopes.
- Не менять стратегию PostGIS/file глобально. Проверить оба режима и существующее
  исключение dev-mini; любое обобщение делать только по доказанному routing-дефекту.

### W9.4. Проверить независимость от региона и данных

Добавить отдельные компактные native/pybind/REST тесты:

- одинаковая топология с произвольными pack IDs и разными graph versions;
- EU координаты и контрольные точки других полушарий, нулевой меридиан,
  границы WGS84/антимеридиан; NaN/Inf и выход за диапазоны отклоняются;
- несмежные signed-int64 ID, включая отрицательные, 0 и границы диапазона;
- совпадающие ID в двух независимых графах; повторные запросы не смешивают пути,
  metadata и overlays; ошибка загрузки не меняет ранее работающий graph;
- lifetime metadata после освобождения/изменения входных Python объектов;
- eager и lazy construction, отсутствие binding, несовпадение native identity,
  отказ до установки graph в cache; никакого обязательного native import
  для fixture/read-only startup;
- directed/disconnected/parallel edges, same-node, invalid endpoints;
- Dijkstra и A* дают одинаковую оптимальную длину; порядок равных путей
  проверять только там, где он действительно закреплён контрактом;
- в REST возвращается версия выбранного snapshot, не предыдущего/default pack;
- отдельно проверить реальный публичный `/data-packs` с внедрённым новым registry,
  затем `/roads` и `/routes/compare`, с DB catalog и без него. Unit-test только
  метода `shortest_path` не подтверждает поддержку arbitrary pack во всём пути;
- новый pack без risk_context возвращает shortest и unavailable safest;
  ошибка каталога не подменяется fixture US routes.

### W9.5. Завершение

- Документ `docs/planning/week-9-participant-2.md`: требования, реализации,
  команды, результаты и точные SHA совместимости.
- Собственные новые тестовые файлы для source-agnostic поведения; минимальные
  правки существующих shared тестов. Без массового форматирования и переносов.
- Полная матрица CI из раздела 8 общего плана, пробные слияния с актуальными PR и review.

## Декомпозиция коммитов и обязательные результаты

1. Contract + native metadata + native tests; сохранить старые signatures/results.
2. pybind/registry/catalog changes + соответствующие regression tests.
3. CI wiring и delivery report. Каждый коммит компилируется и не содержит W10-кода.

Предлагаемые **новые** файлы (сначала проверить, не существуют ли уже):
`cpp-router/tests/source_agnostic_test.cpp`,
`backend/tests/test_week9_router_boundary.py`,
`docs/planning/week-9-participant-2.md`.
Имена не являются уже существующими test targets; после создания подключить их
к CMake/pytest и к native-enabled CI, а не только к общему pytest с возможным skip.

Приёмочная матрица:
- W9-A: нейтральная география/единицы/ID → native cases, включая A*=Dijkstra.
- W9-B: новый доверенный pack проходит registry→pybind→REST без hardcoded name.
- W9-C: metadata принадлежат graph, переживают input lifetime, mismatch отклоняется.
- W9-D: старые dev-mini/Houston, signed IDs, same-node/risk контракты сохраняются.
- W9-E: main и relevant PR combinations проходят text + functional checks.
- W9-F: все обязательные jobs фактического финального CI успешны.

Использовать общий раздел 8 и regression matrix R01–R14; для неизменяемых областей
выполнить существующие проверки, новые tests добавлять лишь при непокрытом риске.
При отсутствии DB/Docker не отмечать DB/Compose как passed; продолжить остальные
работы и явно указать, какие gates нужно подтвердить на GitHub.

## Передача агенту W10

Завершить W9 отчётом: branch/head/base, PR URL (если создан), реальные checks,
изменённые public metadata accessors, регистрация нового manifest, открытые вопросы.
**Не запускать W10 автоматически и не создавать её ветку от W9.**
W10 стартует от main после принятия W9; при squash передать именно merge SHA,
а не проверять включённость старого feature SHA через ancestry.
Название PR: `feat(router): complete Week 9 participant 2 source-agnostic routing`.

Короткая команда для нового агента:
> Выполни только неделю 9 участника №2 по этому файлу и общему плану.
> Работай в konash/week-9-participant-2-source-agnostic-router.
> Выполни все acceptance gates; результаты и недоступные проверки запиши честно.
> Неделю 10 не начинай; main не сливай.
