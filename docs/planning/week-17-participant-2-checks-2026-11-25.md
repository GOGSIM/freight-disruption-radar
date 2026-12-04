# W17 · участник №2: локальная проверка 25 ноября

Проверенный код: `23f19e9e49356fb8f502e7e5b08865f64a62a43a`.
Дата: 25.11.2026, Europe/Moscow. Исполнитель: №2.
Основание: [план W17](week-17-unified-product-plan.md), этапы №2 Д4/Д5.
Контракты: [handoff](week-17-participant-2-handoff.md).
[Отчёт 24 ноября](week-17-participant-2-acceptance.md) сохранён как история.

## Интеграция и исправления

Подключена настоящая фабрика карты №1 из #69; параллельный Map удалён.
Конфликт build.mjs разрешён с сохранением shared map publisher, unified shell
и normalizer #68. Авторские коммиты зависимостей сохранены, чужие ветки не менялись.
Собственные изменения №2 после integration merge `4a08da5` касаются frontend,
browser drivers и документов; backend/C++/DB/locks не меняются.

Исправлены сброс поколения и статуса карты при Back/Forward, пустая аналитическая
панель после истории, потеря фокуса в фильтрах и stale risk editor после выбора
другого diagnostic segment. Легенда отражает активные видимые слои, доступна на
телефоне; Escape отменяет выбор и возвращает фокус. Карта режима маршрута теперь
показывает baseline из его карточек; ручные edits остаются в сценарном режиме.
Подробная таблица учитывает temporal_overlap=false. Для отсутствующей EU analytics
показаны причина, инструкция подготовки и retry. Полигон отклоняет 501 изменение
атомарно и допускает ровно 500, включая уже выбранные IDs.

## Реально выполненные проверки

- Node 24.22.3: **219 tests passed**, 0 failed/skipped; syntax 19 modules,
  lint/typecheck/build и diff checks. Финальный frontend Docker image собирается.
- Frontend client → настоящий HTTP resolve → C++/PostGIS: пять source-coordinate
  cases (четыре ненулевые пары и zero), reverse, три отрицательные пробы,
  success/unreachable persistence и GET-only история; 46 HTTP requests, status ok.
- CUA, настоящий браузер: смешанный ввод, keyboard candidates, empty/ambiguous,
  address invalidation, map picking, polygon → directed 101/102 → 3000/3600 м,
  saved reload с одним прежним DB result, manual zero и native trace, directed
  road click под route, diagnostic selection, unreachable с baseline и zero/null.
- Проверены 13 legacy страниц и legacy ссылка на прежний immutable result.
  Back/Forward восстанавливает валидный выбор без неявного inference.
- Desktop: 3 территории × 3 режима, один canvas, без чужих KPI/горизонтального
  overflow. EU route/scenarios/analytics на 320/390/768 px: header помещается,
  attribution не перекрыта. Мобильные drawer, legend и Escape проверены отдельно.
- Реальные Demo/EU DB summaries и внутренние таблицы: 150000 т/2 потока и
  44000 т/3 GDACS-centroids/NULL money; Houston не подменяется Demo аналитикой.
- Изолированный fault proxy: 429/503/504 поиска, явный retry, координатный native
  route после отказа; tile outage/retry с сохранением geometry/visibility;
  отсутствие EU analytics и восстановление по кнопке. Это fixtures, не live outage.
  После 429 до явного retry счётчик searches оставался равен 1. Proxy остановлен.

### Живой Photon через новый shell

Четыре публичных поиска, явный выбор кандидатов. Результаты относятся к фактически
вернувшимся координатам; не к прежним offline source points и не к въездам.

| Пара | Фактические coordinates A → Б | C++ forward / reverse |
|---|---|---|
| EU 1 | 51.9271105,4.4417679 → 51.4410696,6.7741181 | 220418.495 м / unreachable |
| Houston smoke v2 | YMCA 29.7522877,-95.3705766 → Cathedral 29.7498773,-95.3686941 | 261.309 м / unreachable |

YMCA выбран по имени вторым результатом, а не автоматически первым. Для EU
сохранён полный arrival-state contract, route POST содержит исходные coordinates.
После swap прежние cards/route очищаются до нового направленного расчёта.
Неудачный исторический Houston 2 из Д4 не переписан в pass; smoke v2 — другая
пара из #68. Ненулевые source-coordinate cases по-прежнему проверены отдельно.

### EU performance на этой машине

Настоящий `/roads`: **162787 features**, graph
`eu-osm-corridor-20261108-56f41ba47f7c-v2`.
Wire encoding identity: 48564046 bytes, decoded столько же; compressed transfer
не заявляется. Отдельный HTTP probe: headers 4539.8 ms, body 429.0 ms,
JSON.parse 339.1 ms. Это один локальный замер, не SLA и не scientific benchmark.

Browser: submit дорог в MapLibre около 631.7 ms, первый source-ready frame около
3241.6 ms; последний замер max long task 1932 ms. Source-ready включает worker/
frame и не равен длительности блокировки UI. Предыдущий cached view switch —
10.2 ms; дороги не загружаются и не клонируются заново на каждом view/input.
Первый EU load остаётся тяжёлым; новый общий performance/freeze baseline должен
быть согласован командой, исторические W16 цифры не подменяются.

## Матрица A01–A28: зона №2

Pass означает указанную локальную проверку на этой дате/коде; не заменяет team
review, remote CI, acceptance №1/№3 или clean/restore общего кандидата.

| ID | Статус №2 | Доказательство / оставшееся общее условие |
|---|---|---|
| A01 | pass | единый shell, один canvas |
| A02 | pass | 9 desktop экранов, pack/view и stale-context guards |
| A03 | pass | baseline/точки сохранены, camera не сбрасывается view-only переходом |
| A04 | pass | свежие YMCA/Cathedral candidates → настоящий C++ 261.309 м |
| A05 | pass | свежие EU candidates → полный runtime graph, ML unavailable |
| A06 | pass | явный synthetic Demo catalog |
| A07 | pass | mixed address/coordinates, coordinates и диагностические ID |
| A08 | pass | два map clicks, swap, очистка и directed recomputation |
| A09 | pass | edit текста снимает выбор и прежний результат |
| A10 | pass | реальные Demo empty/ambiguous и явный EU candidate |
| A11 | pass frontend | snap rejection в UI, три HTTP probes до route; direct POST gates — #68 |
| A12 | pass | invalid numeric/ID/URL до transport, без fake coordinates |
| A13 | pass fixtures | 429/503/504, Retry-After, explicit retry, coordinate native route |
| A14 | pass | generation/abort guards, ignored AbortSignal regression |
| A15 | pass fixtures | отказ tiles, overlays/visibility сохранены, retry; OSM live отдельно |
| A16 | pass | layer/legend/popup и directed ID; мобильная legend и attribution |
| A17 | pass | directed blocks, неизменный baseline, native persistence |
| A18 | pass | CUA polygon 101/102; unit boundary 501 rejected/500 accepted |
| A19 | pass | saved unreachable без текущей geometry/метрик, baseline сохранён |
| A20 | pass | immutable GET/reload, explicit new baseline, разные result IDs |
| A21 | pending team | combined clean/repeat/restore и second-person run №3 не повторялись здесь |
| A22 | partial team | существующие MVP/EU panels работают; будущий полный analytics модуль №1 и общий review открыты |
| A23 | pass fixtures | нет Demo KPI, есть причина/подготовка, refresh читает реальные 44000 т |
| A24 | pass | все 13 adapters, query identities и сохранённый result |
| A25 | pass | Back/Forward, монотонное поколение, аналитические options и GET-only reload |
| A26 | pass locally | 320/390/768, keyboard candidates/filter/dialog/drawer/legend/Escape |
| A27 | partial team | composition проверена; окончательное сравнение с референсами — совместно с №1 |
| A28 | pass locally | чистый основной browser console; контролируемые HTTP errors отделены от JS errors |

## Зависимости, публикация и пределы

Проверены main `63d666eea08aade32011625c3a0af88de64f2a2e`, #68
`7ffe78fc56f958d278e3cabfa0a6b1121b32d579`, #69
`6c82b00121f1502112190c8acb393a794f0ee144`. Оба PR включены как зависимости;
текущие merge-tree checks чистые. После их merge/squash в main нужно обновить базу
нашего PR и повторить интеграционные checks, не force-push чужую историю.

Browser checks выполнены через CUA; отдельный headless запуск старых driver
entrypoints здесь не выполнялся. Они сохранены, проверены на синтаксис и теперь
ждут source-ready frame вместо промежуточного кадра. GitHub Actions оценивается
только по фактическим runs; отсутствие run не является green CI.

Остаются shared frontend review №1/№3, их полный analytics module/совместная
приёмка, combined README/restore rehearsal и согласованный W17 freeze baseline.
Наша локальная реализация этапов Д4/Д5 не объявляет всю W17 принятой. Production
defaults, policy thresholds, ML guard, graph/algorithm и W16 inventories не менялись.

Изолированный runtime: frontend 18086/API 18006/DB 15436, test-only policy.
API использует прежний native image с readonly mounts текущих sources, не новую
clean/locked API-сборку. Старый пользовательский stack 8080/8000/5432 сохранён.
Локальные JSON/logs/JPEG: ignored `build/week17/day5/`, browser-checks.json,
native-http.json, roads-performance.json и screenshots; build/raw/models не коммитятся.
