# Week 12 — участник №1

Reference design: `009_ml_registry.sql`, не production migration. Применяется после road schema. Alembic и Explanation API передаются №3.

models хранит неизменяемую версию артефакта с SHA-256. metadata содержит target definition, feature schema, training data version, calibration, threshold и evaluation metrics. model_runs фиксирует модель, граф, risk version и контекст hazard/time window. Публиковать run, predictions и explanations одной транзакцией; опубликованные записи не изменять. Ограничение immutable publication должно быть реализовано в migration/API участником №3.

Составные FK исключают предсказания для чужого графа. Один run содержит одно предсказание на directed edge; обратное направление независимо. Вероятность обязательна; отсутствие prediction не эквивалентно нулевому риску. Удаление используемых моделей запрещено FK. Полный SHAP vector хранится в features; API проверяет уникальные имена и конечные contributions. JSON CHECK проверяет только тип контейнера. output_space отделяет raw score от probability; после calibration сумма SHAP не обязана совпадать с показанной вероятностью.

Risk Factors UI: после build открыть risk-factors.html. Это автономный preview с вводом JSON, маркированным synthetic example, top-10 по абсолютному вкладу, знаком вклада, model version, edge и вероятностью. Ошибочный ввод очищает старый результат. API hookup и общий checkpoint требуют работы №2/№3.
