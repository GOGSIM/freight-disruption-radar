# [DB/ROUTER/API] Согласовать назначение O-D потоков FAF на дорожный граф

Статус: локальный черновик Issue, ещё не опубликован.
Владелец дизайна: №1. Участники: №2 (routing), №3 (ETL/API).
Основание: README §§7,18,20,28. Связь с PR: добавить фактический номер.

## Проблема

FAF содержит объёмы между зонами, а не дорожные рёбра. Прямой JOIN потока с OSM
невозможен. Нужна воспроизводимая связь, не зависящая от товарной категории.

## Предлагаемая последовательность

1. Manifest фиксирует релизы flows/zones/network, graph_version, eligible classes,
   CONNECTOR_MAX_DISTANCE_M, connector policy и assignment_version.
2. Для зоны вычисляем ST_PointOnSurface, затем ближайший eligible node по метрам.
   При равенстве расстояний выбираем минимальный внутренний node ID.
3. Узел за пределами threshold -> unresolved, reason, validated=false; маршрут
   не запускается. Manual override хранится явно и проверяется на тот же graph.
4. №3 передаёт №2 уникальные O-D пары и connector node IDs. Роутер считает baseline
   distance route один раз на O-D в выбранном snapshot/assignment_version.
5. №2 возвращает status, ordered int64 EdgeIds, distance. №3 проверяет snapshot,
   связность, endpoints и сумму length_m, затем атомарно сохраняет assignment/edges.
6. Exposure связывает flows той же O-D с выбранными assignment и impact versions.
   EXISTS по route_edges/impacts считает каждый flow один раз независимо от числа
   пересечённых рёбер и геометрий. SUM(DISTINCT tonnage) использовать нельзя:
   разные flows с одинаковым тоннажем должны учитываться оба.

## Контракт результата, Week 3 decision

Нормативные статусы C++ и правила результата: `contracts/route-result-v0.md`.
Требования к connector: `contracts/zone-connector-v0.md`.

| Поле | Смысл |
|---|---|
| origin_zone_id / destination_zone_id | Внутренние IDs версии зон |
| network_release_id / graph_version | Неизменяемый снимок |
| assignment_version | Версия routing policy, параметров и tie-break |
| status | ok / unreachable / unresolved |
| edge_ids | Упорядоченный список; пустой для неуспеха |
| distance_m | NULL для неуспеха; 0 при совпадающих connector nodes |

Разные зоны могут иметь один connector node: ok, пустой путь, distance=0.
Положительная длина не нужна для такого пустого маршрута. Для равных путей
зафиксирован deterministic v0 tie-break: priority `(distance_m, NodeId)`,
outgoing edges по возрастанию `EdgeId`, равная стоимость не меняет predecessor.

## Приёмочные сценарии

- [x] dev-mini 1 → 6 даёт [101,103,105], distance=3000.
- [x] Обратное направление использует отдельные направленные edges.
- [ ] Два commodities одной O-D используют один baseline assignment.
- [ ] Повтор расчёта той же версии не создаёт дубликаты.
- [ ] Edge из другого graph snapshot отклоняется.
- [ ] Нет eligible node / превышен threshold -> unresolved, без invented route.
- [x] Нет пути -> unreachable; source=target -> ok, 0, [].
- [ ] Если событие затрагивает два ребра одного маршрута, поток учитывается один раз.
- [ ] Обновление графа не переиспользует устаревшие connectors и assignments.
- [ ] Отсутствующая стоимость остаётся NULL; смешанные валюты не суммируются.

## Выявленные расхождения bootstrap

В dev-mini два потока zone-west → zone-east: FOOD 90000 и CHEM 60000.
При baseline [101,103,105] и affected edges [103,104] затронуты оба потока:
150000 единиц weight_tons и 240000000 USD, после подтверждения определения единиц.
Но contracts/examples/hazard-exposure.json содержит только FOOD: 90000/140000000.
Это не доказанный результат расчёта. №3 должен либо документировать фильтр FOOD
в контракте, либо согласовать обновление fixture и тестов. №1 не меняет чужой
контракт молча. Обратное ребро 104 не должно удваивать exposure.

## Распределение работы

- №1: схема, ограничения, семантика агрегации, SQL design.
- №2: directed routing, EdgeId, statuses, deterministic tie-break.
- №3: manifests, connectors ETL, loader, persistence и API contracts/tests.

Завершение: согласованный контракт и автоматизированные fixture-проверки после
реализации. Создание этого файла не закрывает Issue и не означает командное одобрение.
