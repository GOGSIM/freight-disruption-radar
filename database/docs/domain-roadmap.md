# Границы схем и оставшиеся сущности

W1 фиксирует предметные сущности; не все поздние таблицы требуют финального DDL сейчас.
Источник архитектуры — README §§18, 28. Ниже связи концептуальные, не готовые миграции.

| Схема / сущность | Ответственность и будущие связи | Детализация |
|---|---|---|
| meta: sources, releases, ingestion_runs | Происхождение и история загрузки | Словарь W1 |
| core: справочники, flows, zones, graph, hazards | Нормализованные данные | Словарь W1 |
| core.corridors | Именованный коридор, территория, версия определения | До corridor analytics |
| core.corridor_edges | corridor_id → corridors, edge_id → road_edges; graph version, порядок/членство | После решения: коридор — линия или набор дорог |
| core.disaster_declarations | release/source_record_id, регион, период декларации; FEMA evidence | До hazard/ML этапа; не считать декларацию тем же hazard event |
| analytics: assignments, route_edges, impacts | Производные результаты с версиями | Словарь W1 |
| analytics.scenarios | Сохранённый сценарий, базовый graph version, владелец, время | W11 |
| analytics.scenario_edge_overrides | scenario_id + edge_id, blocked, nullable risk_override [0,1] | W11; один override на edge |
| analytics.scenario_results | scenario_id, O-D, версия расчёта, результат и метрики | W11; base graph не изменяется |
| ml.models | Идентификатор/версия модели, artifact URI/checksum, статус | W12 |
| ml.model_runs | model_id, input releases, split, cutoff, параметры, метрики | W12; воспроизводимость |
| ml.risk_predictions | model_run_id, entity/edge, вероятность [0,1], срок действия, predicted_at | W12; grain согласовать с ML target |
| ml.prediction_explanations | prediction_id, feature, значение и вклад | W12; единицы и метод объяснения |

## Что не добавляем неявно

- Data pack пока версионируемый manifest; отдельную таблицу data_packs README не задаёт.
  API pack ID выбирает точный набор релизов, граф и параметры, а не произвольный latest.
- ML prediction — не поле severity у hazard. Edge risk = max активных probability
  по README; отсутствие prediction нельзя выдавать за доказанную безопасность.
- Сценарий не меняет core.road_edges. Overrides применяются только в запросе.
- Materialized views, partitioning и SQL performance — позднее, после измерений.

## Provenance и временная совместимость

Каждая загрузка проверяет manifest: совместимость релизов зон/flows, дорожного
снимка, периода перевозок и периода анализа hazards. У годового потока нет
почасового распределения: exposure годового объёма не означает фактическую потерю
груза во время события. Такие числа нельзя называть наблюдённым ущербом.

## Статус

Каталог покрывает все таблицы README §18. Поздние поля требуют review владельцев.
Полный DB DoD включает Alembic, реальные данные, API consumers и DB-тесты;
он не заявляется выполненным по документам W1.
