# W17 · Полное ревью и исправления участника №2

Дата: 05.12.2026, Europe/Moscow. Общий Draft [PR73](https://github.com/GOGSIM/freight-disruption-radar/pull/73).
Исправленный runtime: **`da0a800a379ba9c2dd54d36912d83ea74b944816`**.
Родитель: `05ce675d079b90916c7c5c47800dba3d15b6bdd6`; main при проверке:
`e993b08dfe02575d44a31428f131f633ebbc73a8`. Документы после runtime его не меняют.

Основание — [план и роли W17](../planning/week-17-unified-product-plan.md),
UI-2/PERF-2/REG-2 в общем MR, [материалы №1](w17-participant-1-2026-12-04.md) и
[короткое общее ревью GOGSIM](https://github.com/GOGSIM/freight-disruption-radar/pull/73#issuecomment-7437305747).
Последнее опубликовано участником №3; его авторство не подменяется авторством №1.

## Что исправлено

**UI-2.** Пример зависит от подтверждённых capabilities исходного `dev-mini-v1`.
При policy=null/draft он заполняет строковые ID1→6; при active policy — исходные
координаты этих учебных узлов. Policy не включается автоматически. До готовности
нужного графа кнопка выключена; иной граф не получает выдуманные ID. Пояснение
режима показано рядом с кнопкой. ID-пример отмечает на карте реальные узлы из
закреплённого каталога. Заполнение не делает POST, расчёт требует кнопки.

**PERF-2.** Для реального EU fetch JSON читается в отдельном module worker.
На основной поток поступает максимум1024 features за сообщение с подтверждением
получения каждой порции. Данные не сериализуются повторно в JSON и не сужаются:
строковые int64 и все координаты сохраняются. Полная строгая валидация, freeze,
cross-batch duplicate guards и индекс остаются перед публикацией snapshot.
Неполный/устаревший/отменённый ответ не попадает в кеш. Worker завершается после
ответа/ошибки/отмены. Недоступный startup допускает обычный fetch до начала HTTP;
после начала запроса скрытого повторного HTTP нет. Инъецированный fetcher сохраняет
свою семантику. Небольшие графы и среды без Worker используют прежний путь.

Индексация использует бюджет8мс между проверяемыми порциями вместо обязательного
таймера после каждых2048 features. При смене территории видимое loading появляется
сразу, форму можно заполнять до готовности дорог. Архитектура shared-map №1,
20 частей MapLibre и readiness после всех частей не менялись.

Contracts/API/C++/DDL/ML/workflows/locks не менялись. Исходные координаты после
resolve, весь набор EU arrival states, identity headers и guards, нулевой путь,
immutable history, отмена async selection и восстановление черновика сохранены.
Контраст кнопки аналитики из6e87b00 сохранён и проверен в браузере.

## Измерения до и после

До: `f8a24f2565e64b4f864aa286aa3e66d3fde75d5e`. После: runtime выше.
Один Windows Chromium159.0.8154.6, software SwiftShader,1280×800; новый context
и документ для каждого запуска. В одном процессе чередовались before/after:
по3 перехода Demo→EU и по1 отдельному открытию EU. API предварительно прогрет,
настоящие HTTP/native/GeoJSON, тайлы заменены локальным тестовым PNG. Это не
холодный GPU, телефон или сравнение с Apple M1 из отчёта №1.

В каждом запуске **162787 features /20 частей /1 canvas**; новых GET roads при
прогретом переключении вкладок нет. Вход:48564046 decoded bytes,
SHA-256 `8022ef837458a79e0522693f64853227b73e38f14d1ab2a5be1ba0c2e3f29830`.

| Наблюдение | До | После |
|---|---:|---:|
| Самая длинная задача документа | 253–316мс | 96–107мс |
| Loading после клика EU | 962–1111мс | 2,6–3,6мс |
| Индексация, включая yields/callbacks | 463–493мс | 35–40мс |
| Заполнение поля во время подготовки | 16–66мс | 40–76мс |
| Прогретые вкладки | 29–64мс | 27–74мс |
| Ready всех частей от начала подготовки renderer | 4,59–5,22с | 4,33–4,50с |

Ввод остался в пределах200мс, вкладки —300мс; ускорение самого ввода из этой
вариативности не выводится. `bodyDecodeParseMs` включает ожидание/чтение body и
JSON, а не только CPU JSON.parse; после изменения это worker timer. `assemblyMs`
включает сообщения/yields; ready — timer renderer, не весь HTTP-путь.
Полное устранение задержек на любом WebGL/железе не заявляется.
[Восемь замеров и long tasks](w17-participant-2-2026-12-05/eu-before-after.json).

## Проверки

- **348 relative +348 absolute frontend tests**,0failed/skipped, Node24.22.3.
  Проверены фактически сгенерированные `/api/v1` и абсолютный VITE_API_URL с
  завершающим слешем. Check-unified/lint/typecheck/build PASS. Итоговый dist — relative.
  Добавлены14 случаев:3 режима policy, недоступный/иной Demo graph и10 transport/
  cancellation/identity/immutable/error regressions нового reader.
- Независимый чистый Linux clone backend source **f8a24f2**, существующий compiled
  API/native image, без сети во время pytest: **812 passed,117 DB skipped,
  48 subtests,4 warnings**. Backend/C++ исходники побайтово совпадают с новым
  runtime; это не полный Python-прогон новой frontend/freeze identity. Специальные
  DB-профили не объявляются проверенными за счёт skips.
- Настоящий отдельный Compose/API/C++/PostGIS: штатный bootstrap, checksummed
  EU import, согласованные Demo150000т/EU44000т/Food13000т. Использован существующий
  API image `sha256:6efb225ceda9ac27d44f12c5ba2fb2998dd695392047105896b8937a750b7333`
  с read-only текущими source mounts; Python3.11.18/FastAPI0.165.0/Pydantic2.14.4.
  Новый полный API image/обучение/dump/restore/санитайзеры здесь не выполнялись.
- Default policy[]: заполнение ID1→6,0 скрытых POST; явный native расчёт3/3,6км.
  При явно включённой **изолированной test policy** — координаты→resolve→native,
  исходные координаты не заменены snapped. Same-node:0м,[] edges,0/0risk,geometry=null.
  После проверки test policy удалена из собственного стенда; provider off сохранён.
  [Policy и zero case](w17-participant-2-2026-12-05/configured-policy-result.json).
- **REG-2 в Chromium:** Enter/focus; clear/swap без auto POST; invalid→valid edge;
  real scenario save/recompute; GET-only immutable saved-link reload; mobile polygon
  и возврат фокуса на320/390/768/1280px; fullscreen enter/exit и отдельный zoom;
  503→leave→failed reentry→successful retry с именем/101/ID без POST до Calculate;
  Demo/EU filter/table, Escape/focus, очищение метрик в Houston и контраст.
  Ошибок pageerror нет. Только Demo capabilities503 — явный fault fixture;
  остальные API/native/DB запросы настоящие, Photon не включался.
  [UX checklist](w17-participant-2-2026-12-05/ux-result.json).

[Default Demo](w17-participant-2-2026-12-05/default-demo-fixed.png) ·
[Configured Demo](w17-participant-2-2026-12-05/configured-demo-fixed.png).
Эти два снимка используют тестовые тайлы; это функциональные evidence, не A27.
Скрипты/полные логи, browser binaries, source bundle и test data остаются ignored
в `build/review-dec05/`, не добавлены в Git. Первые попытки QA исправляли только
предусловия драйвера (новый baseline для рисования, раскрытие service details,
локализованный fault message); это не найденные дефекты приложения.

## Ревью остальных частей и передача

Проверены накопленные backend/auth/seed/analytics изменения, отчёты и исходные
материалы №1/№3. Прежнее P3 response body исправлено и остаётся closed. Новых
подтверждённых дефектов чужих частей не найдено; прежние source-bound результаты
не объявляются новыми собственными live/restore прогонами. Все возможные пути и
каждая платформа этим ревью не покрыты.

Во время работы №1 опубликовал05ce675 с тремя
[исходными референсами](w17-participant-1-2026-12-04/a27/references/route.jpg).
Коммит получен fast-forward, изображения просмотрены: это нужные макеты
«Маршрут/Сценарии/Аналитика», не текущие UI-снимки. Дубли PNG из пользовательских
вложений не добавлены. Независимую A27 теперь можно завершить по доступным
оригиналам; окончательное решение остаётся за №3 и командой.

Повторная трёхсторонняя проверка main/актуального PR чистая. Ветки участников,
main, base и Draft не менялись. В работе только общий MR73; нового MR нет.

**Передача FREEZE-3 участнику №3:** source `da0a800a379ba9c2dd54d36912d83ea74b944816`.
Backend437 файлов проходит `--require-integrated`. Router теперь604 файла:
изменились/добавлены ровно8 UI source/test inputs, старый snapshot600 файлов
ожидаемо не совпадает. Его не переписывали ради зелёного gate; нужен новый
согласованный capture и соответствующая итоговая INT-3. W16 JSON/checkers
не менялись. Shared frontend/performance требует независимого ревью №1.

CI-3 остаётся решением владельца: отсутствие Actions runs не считается green.
Новая независимая A27, финальные INT/CI/FREEZE и разрешение пользователя на
слияние не заменяются этой проверкой нашей части. Production policy и реальные
Houston/EU ML-модели не активированы.
