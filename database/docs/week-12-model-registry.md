# Week 12 — участник №1

009_ml_registry.sql — reference-копия SQL upgrade миграции 202611100001 из main ecf1ea9. Production использует Alembic; reference нельзя запускать поверх существующей миграции.

Схема согласована с PredictionStore: models/model_runs имеют ключ model_version; prediction_batches — batch_fingerprint; risk_predictions — (batch_fingerprint, edge_id); prediction_explanations — (batch_fingerprint, edge_id, rank). Факторы хранятся отдельными строками, method использует tree-shap/linear-shap, output_scale — raw-margin/log-odds/probability. Триггеры запрещают UPDATE/DELETE опубликованных записей. FK обеспечивают связь факторов с prediction и моделью; ссылки на дорожный граф проверяет сервис, а не FK этой схемы.

Risk Factors принимает фактический API payload из contracts/examples/risk-explanation.json, сохраняет identity и разделяет вклад в некалиброванный выход и калиброванную вероятность. После сборки открыть risk-factors.html. Это preview с вводом JSON, без автоматического получения объяснения выбранного маршрута.

Проверка reference: SQL побайтно после нормализации отступов соответствует upgrade миграции. Проверка записи/чтения PostgreSQL выполняется backend/tests/test_week12_registry_db.py в интегрированном проекте; локально в этой правке PostgreSQL не запускался.

Risk Factors displays up to five factors, matching PredictionStore. Required provenance fields are validated before rendering; calibration_version may be null.
