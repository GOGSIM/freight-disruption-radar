# docs(db): модель данных, ER v0 и макет карты для W1

## Что изменено

O-D потоки требуют явной связи с дорожным графом, чтобы spatial exposure не
удваивал объёмы. Добавлены словарь 19 таблиц, ER, правила версионирования графа,
коннекторов и baseline assignment. Стартовый набор из шести таблиц включает transport_modes.

Добавлены автономный Map/Analytics wireframe и черновик Issue FAF → OSM.
По review GOGSIM добавлен synthetic provenance case с NULL и отдельным unique key,
сохраняющий текущий dev-mini manifest. External provenance остаётся обязательным.
Расхождение exposure с двумя потоками одной O-D вынесено на review; fixtures не изменены.

## Проверка

Структурно проверить соответствие Mermaid исходника и блока README, все FK targets,
наличие сущностей README в словаре/roadmap. Bootstrap маршруты и exposure проверяются
по локальным файлам fixtures. DB-тесты/миграции не запускались. Browser QA новой
расширенной схемы и HTML ещё требуется.

## Review и ограничения

№3: схема, ETL, provenance, units, grain и контракты; №2: routing и wireframe.
Поздние scenarios/ML/corridors имеют концептуальный каталог, без финального DDL.
Issue: локальный docs/planning/route-assignment-issue.md, номер добавить после публикации.
Работа ещё не закоммичена в рамках дополнения W1.
