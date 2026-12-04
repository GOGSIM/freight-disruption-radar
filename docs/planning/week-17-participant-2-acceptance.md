# W17 · участник №2: проверка кандидата

Исторический отчёт 24 ноября. Актуальное продолжение —
[проверки 25 ноября](week-17-participant-2-checks-2026-11-25.md).
Ниже сохранены исходные SHA, результаты и открытые на тот момент условия.

Дата: 24.11.2026. Исполнитель: участник №2. Проверенный код:
`247d8ca961731d22b66a1d2fe9e899752a90ce07`.
Основание — [план W17](week-17-unified-product-plan.md), раздел участника №2.
Контракты подключения — [handoff](week-17-participant-2-handoff.md).

Это кандидат для интеграции, а не акт завершения всей W17. Pass ниже относится
к указанной проверке; partial/open не считаются пройденной совместной приёмкой.

## Объём и зависимости

Реализованы shell и tokens, store/URL, адресный и координатный ввод, ID-режим,
resolve с исходными координатами, shortest/safest, общий map lifecycle,
Scenario core с native diagnostics, directed overrides и polygon selection,
immutable scenario/result links, GET-only история, legacy adapters и внутренние
analytics/details slots. Существующие MVP/EU валидаторы переиспользованы;
`MvpContext.routing_data_pack=None` не изменён.

Собственный diff — frontend, browser entrypoints и документы №2. Backend, C++,
миграции, dependency locks и production policy не меняются. Ветка основана на
зависимости #68; PR должен показывать diff относительно `codex/week17-participant3`.
После включения #68 в main потребуется проверить и сменить базу PR.

| Проверенный источник | SHA |
|---|---|
| main | `63d666eea08aade32011625c3a0af88de64f2a2e` |
| PR #68, API/proxy №3 | `d55be6a42da1c1acaf9ff8d3b7e2746fae68359b` |
| PR #69, данные/карта №1 | `6a4e75169a161bcc5d7b4640cc79d166bb85efac` |

Трёхсторонняя проверка с каждым из этих refs не обнаружила текстовых конфликтов.
В #69 пока есть только `features/shared-map/map-controls.js`, импортирующий ещё
не опубликованный `shared-map.js`. Он не подключается автоматически. Shell имеет
точки injection для полного модуля №1; совместная интеграция остаётся открытой.

## Среда и воспроизводимость

Node 24.22.3. Отдельный Docker project `freight-w17-p2`: frontend 18086,
API 18006, PostGIS 15436. Старый `freight-local-full`, личные .env, volumes и
чужие worktrees не менялись. Frontend image собран из актуальных исходников.
Для API использован существующий native image `freight-radar-api:week11` с
readonly mounts актуального кода #68; это не новая clean/locked API-сборка.
C++ sources по сравнению с этим кандидатом не менялись.

Policy `w17-p1-test-bbox-v1` загружена только в выделенный тестовый API:
Houston 500 м / EU 1000 м, включительный bbox исходной координаты,
сравнение distance до округления, без обрезания графа. Photon включался только
в этой среде для ограниченной live-проверки. Defaults проекта не изменены.
EU analytics импортирована loader-ом с проверкой закреплённых source hashes.

Из `frontend` прошли `check-unified`, lint, typecheck, build и **202/202 tests**,
0 failed/skipped. Итоговый frontend Docker image собирается. Локальные логи,
native JSON и screenshots находятся в игнорируемом `build/week17/`.
Команды native rehearsal приведены в handoff.

Реальные HTTP resolve → C++ checks frontend-клиента:

| Исходная пара №1 | Forward, м | Reverse |
|---|---:|---|
| Houston 1 | 773.111 | unreachable |
| Houston 2 | 567.609 | unreachable |
| EU 1 | 220418.494855 | unreachable |
| EU 2 | 567.869289 | 5972.873784 м |
| Houston zero | 0, edges=[], geometry=null | 0 |

Все пять cases прошли с native diagnostics; три отрицательные bbox/snap пробы
отклонены до route POST. Demo: 3000 м → блокировка → 3600 м; оба выхода
заблокированы → сохранённый unreachable. Чтение результата выполняет только GET.

Live browser: явно выбранные Photon объекты Houston 1 дают 773.111 м;
swap очищает прежний результат и новый расчёт показывает unreachable. Одна
origin-подсказка использовала cache немедленно предшествовавшего live API запроса,
а не считалась повторным независимым обращением к Photon. Предыдущий 503 поиска
не маскировался fixture/пустым успехом. Эти candidates не приравниваются к
source-coordinate парам. Positive-live gate Houston 2 из #68 остаётся открытым.

## Матрица A01–A28

Все строки относятся к указанному SHA и дате; исполнитель — №2.

| ID | Статус | Проверенное поведение / оставшийся шаг |
|---|---|---|
| A01 | pass | CUA: общий shell, территория/вкладка, один canvas |
| A02 | partial | Демо/Houston/EU и смена views проверены; полная матрица с модулем №1 открыта |
| A03 | pass | CUA: route/scenarios используют общий baseline и карту |
| A04 | partial | Houston 1 с явным Photon выбором проходит; Houston 2 positive-live открыт |
| A05 | partial | Обе EU source пары проходят HTTP/native; полная EU address UI приёмка открыта |
| A06 | pass | CUA: явный выбор учебных объектов и маркировка synthetic |
| A07 | partial | Координаты/адрес/ID реализованы; вся матрица смешанного ввода требует browser прогона |
| A08 | partial | CUA swap/new directed result; отдельная приёмка кликов с картой №1 открыта |
| A09 | pass | Automated: изменение текста снимает candidate и прежний route |
| A10 | partial | Automated: нет автовыбора/выдуманных координат; live empty/ambiguous matrix открыта |
| A11 | partial | Native: три отрицательные пробы до route POST; прямые backend POST gates относятся к #68 |
| A12 | pass | Automated: неверные числа/ID/URL отвергаются до transport |
| A13 | partial | Live 503 обработан без fake success; полная 429/timeout/retry matrix открыта |
| A14 | pass | Automated: поздние search/route responses не переносятся в новое поколение |
| A15 | partial | Automated adapter сохраняет overlays при tile/style failure; live tile outage открыт |
| A16 | partial | Visibility/context/style lifecycle проверен; совместная popup/legend приёмка №1 открыта |
| A17 | pass | CUA/HTTP/native: directed block, неизменный baseline, отдельный saved scenario |
| A18 | partial | Automated: server-directed polygon selection и bounded batch; browser polygon открыт |
| A19 | pass | CUA/native: unreachable без новой geometry/метрик, baseline и saved result сохранены |
| A20 | pass | CUA/DB/native: immutable result, read-only reload, новая копия после явного действия |
| A21 | open | Общий repeat-start/restore выполняется №3; полный gate этой веткой не закрыт |
| A22 | partial | CUA: Demo 150000 т/2 потока; EU 44000 т/3 центроида/NULL money; вся filter/details matrix открыта |
| A23 | open | UI причины реализованы; отдельная EU no-import browser среда не проверена |
| A24 | partial | Automated/build: legacy mappings и valid identity; полная browser матрица ссылок открыта |
| A25 | partial | CUA GET-only reload и URL validation; отдельная Back/Forward matrix открыта |
| A26 | partial | 1440/1280/768/390/320: один canvas, нет горизонтального overflow, attribution видна; полная keyboard matrix открыта |
| A27 | partial | Композиция трёх референсов перенесена; окончательная visual приёмка с №1 открыта |
| A28 | partial | CUA console без errors, automated нет cloud fallback; общий degraded matrix остаётся №3 |

## Условия до merge / завершения W17

Обновлённые `rehearse-week15-workspace.mjs` и `week16_browser.mjs` проверены на
синтаксис; полный headless запуск этих drivers и GitHub Actions не выполнялись
в этой проверке. Зелёный remote CI не заявляется. CUA и native rehearsal выше —
отдельные реально выполненные проверки, а не замена всего workflow.

Нужны полный модуль карты/аналитики №1, shared frontend review, решение по
Houston 2, совместная A01–A28 приёмка и clean-start/restore №3. Для EU ещё нужно
отдельно измерить raw/compressed /roads, fetch/parse/render и 300 ms переключение;
время HTTP rehearsal не выдаётся за это измерение. W16 freeze inventories и
исторические benchmark evidence не переписаны. Новый baseline согласуется отдельно.
