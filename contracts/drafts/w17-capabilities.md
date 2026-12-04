# w17-capabilities — DRAFT

Не действующий API; согласование №1/№2 ожидается. [Общие правила и индекс](README.md).

### 6.2 `GET /api/v1/data-packs/{id}/capabilities`

Request: `GET /api/v1/data-packs/eu-nl-de-be-2024/capabilities` (без body). `id` обяз., непустая строка до 100 символов, известный pack ID. Вход не может задавать provider URL или обходить readiness.

**200 fixture**: полный EU graph готов, EU analytics не импортирована, Photon configured, его сеть ещё не проверена. 1000 m — только гипотеза draft fixture, не уже применённая настройка.

```json
{
  "id": "eu-nl-de-be-2024",
  "ready": true,
  "graph": {
    "graph_version": "eu-osm-corridor-20261108-56f41ba47f7c-v2",
    "network_release_id": "2026110803",
    "policy_version": "osm-motor-vehicle-major-roads-v2"
  },
  "coverage": {
    "bbox": [4.3, 49.9, 8.9, 52.0],
    "kind": "major-road-corridor",
    "synthetic": false,
    "note": "BBox не гарантирует доступ к сети или связность"
  },
  "endpoint_policy": {
    "version": "w17-eu-draft-1",
    "status": "draft",
    "max_snap_distance_m": 1000.0,
    "distance_metric": "haversine-to-endpoint",
    "destination_mode": "arrival-state-set"
  },
  "capabilities": {
    "routing": {"state": "ready", "reasons": []},
    "analytics": {"state": "unavailable", "reasons": [{"code": "eu_releases_missing", "message": "Нужен полный импорт EU sources"}]},
    "ml": {"state": "unsupported", "reasons": [{"code": "eu_ml_not_validated", "message": "Нет принятой EU модели"}]},
    "scenarios": {
      "read": {"state": "ready", "reasons": []},
      "write": {"state": "ready", "reasons": []},
      "blocking": {"state": "ready", "reasons": []},
      "manual_risk": {"state": "unsupported", "reasons": [{"code": "risk_context_unavailable", "message": "EU risk override недоступен"}]}
    },
    "geocoding": {
      "state": "unknown",
      "reasons": [{"code": "provider_not_probed", "message": "Сеть Photon ещё не проверена"}],
      "provider": "photon",
      "mode": "explicit-search"
    }
  }
}
```

`ready` — **только базовый shortest routing по поддерживаемому существующему способу ввода**, не «всё работает». Предлагается для совместимости с формулировкой W17; предпочтение №2 между `ready` и более явным `routing_ready` зафиксировать до принятия. Draft endpoint policy не разрешает включить новую адресную форму в production: до утверждения threshold UI работает с fixtures, route node API сохраняется.

| Поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| `id`, `ready` | string / bool, обяз. | Active pack, summary shortest readiness |
| `graph` | object либо null, обяз. | Null при отсутствии snapshot; не брать graph identity из Eurostat manifest |
| `graph.graph_version`, `network_release_id`, `policy_version` | Непустые strings, обяз. при graph; policy_version nullable для старого US graph | Точная identity loaded snapshot; network string |
| `coverage` | object либо null, обяз. | Нет достоверной геометрии — null с reason, не мировой bbox |
| `coverage.bbox` | 4 конечных numbers `[minLon,minLat,maxLon,maxLat]`, обяз. при coverage | WGS84, упорядочены, без antimeridian; предварительная территория |
| `coverage.kind` | enum `synthetic`, `extract`, `major-road-corridor`, обяз. | Источник смысла границы |
| `coverage.synthetic`, `note` | bool / string, обяз. | Честная маркировка данных/ограничений |
| `endpoint_policy` | object либо null, обяз. | Null если ещё не выбрана policy; координатный flow тогда не включать |
| `version`, `status` | string / enum `draft`,`active`, обяз. | Версионирование порога отдельно от graph |
| `max_snap_distance_m` | finite positive number, обяз. при policy | Серверная per-pack настройка, клиент не увеличивает |
| `distance_metric` | literal `haversine-to-endpoint`, обяз. | Не расстояние до линии/не drive distance |
| `destination_mode` | enum `node`,`arrival-state-set`, обяз. | EU multi-target semantics |
| `capabilities` | object, обяз.; routing, analytics, ml, scenarios, geocoding обяз. | Ни одну функцию не выводить из другого флага |
| Общий capability | `state`: `ready`,`unavailable`,`unsupported`,`unknown`; `reasons`: array, обяз. | Ready → пустые reasons, другое → ≥1 причины. Unsupported — сознательно нет, unavailable — dependency сейчас отсутствует, unknown — не проверено |
| `scenarios` | read/write/blocking/manual_risk, каждый общий capability, обяз. | Разделить чтение, публикацию и native overlay; policy Origin проверяется на запросе |
| `geocoding.provider`, `mode` | enum `photon`,`demo-catalog`, nullable provider если не configured; mode `explicit-search`, обяз. | Configured ≠ live-ready, публичный URL пользователю не нужен |

Readiness predicates проектировать отдельно и без изменения данных:

| Функция | Положительное доказательство | Примеры причин отказа |
|---|---|---|
| Routing | Manifest и loaded graph identity совпали, nonempty snapshot, нужные native методы доступны, self-check | `graph_not_loaded`, `native_unavailable`, `snapshot_mismatch` |
| Analytics dev-mini | DB ready + доступен сохранённый совместимый context/period; capability означает возможность выбрать context, не готовность любой выборки | `database_unavailable`, `analytics_context_missing`; `routing_data_pack` остаётся null |
| Analytics Houston | Только собственный доказанный сохранённый context; не подставлять dev-mini | `analytics_context_missing` / `analytics_not_supported` |
| Analytics EU | Проверены pinned release metadata, mapping и completeness read-only, отдельная bounded проверка с коротким cache; не весь GeoJSON на каждый GET | `eu_releases_missing`, `eu_release_mismatch`, `database_unavailable` |
| ML dev-mini | Trusted bundle, совместимый repository/context; без hazard контекста — `unknown`/`risk_context_required`, пока нет безопасного preflight | `model_unavailable`, `features_missing`, `risk_context_required`, `prediction_store_unavailable` |
| ML Houston/EU | Houston только существующая approval policy; EU unsupported | `houston_model_not_approved`, `eu_ml_not_validated` |
| Scenario read/write | `_enabled` gates, DB migration/schema/необходимые права проверены без публикации dummy record; без проверки прав — unknown | `scenario_disabled`, `database_unavailable`, `write_not_verified`, `origin_not_allowed` |
| Scenario blocking | Routing + `scenario_path` callable + persistence доступна для API исполнения | `scenario_native_unavailable` |
| Geocoding | Demo catalog локально валиден; Photon configured и недавний реальный transport outcome, иначе unknown | `geocoder_not_configured`, `provider_not_probed`, `provider_rate_limited`, `provider_unavailable` |

Known pack с частью зависимостей down →200 и причины; unknown pack →404. Corrupt server config, не позволяющий построить честный capability ответ, →503; отсутствие БД не должно скрывать доступный file-based shortest. Capability GET не делает inference, ETL, training, scenario writes или публичный поиск. State — наблюдение, последующие route/search всё равно проверяют зависимости заново.

**404 example:** `GET /api/v1/data-packs/missing-pack/capabilities`:

```json
{"error":{"code":"not_found","message":"Unknown data pack","details":{"reason_code":"unknown_data_pack","data_pack":"missing-pack"},"request_id":"w17-cap-404"}}
```

**503 example:** `GET /api/v1/data-packs/dev-mini/capabilities`, invalid server capability configuration:

```json
{"error":{"code":"service_unavailable","message":"Capabilities are temporarily unavailable","details":{"reason_code":"capability_configuration_invalid","data_pack":"dev-mini"},"request_id":"w17-cap-503"}}
```
