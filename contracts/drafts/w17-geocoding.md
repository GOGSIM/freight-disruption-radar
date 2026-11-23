# w17-geocoding — DRAFT

Не действующий API; согласование №1/№2 ожидается. [Общие правила и индекс](README.md).

### 6.3 `GET /api/v1/geocoding/search`

Request example: `GET /api/v1/geocoding/search?data_pack=dev-mini&q=Учебный%20терминал&limit=5&lang=ru`.

| Query поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| `data_pack` | string, обяз., известный pack, max 100 | Выбор territory/provider policy, не DB fallback |
| `q` | string, обяз., trim, 3–200 Unicode characters после нормализации, без control chars | Явный поиск, пустой/короткий запрос →422 и **без upstream** |
| `limit` | integer, опц., default 5, диапазон 1…5 | Максимум возвращаемых кандидатов; не unlimited lookup |
| `lang` | string, опц., default `en`, allowlist `en`,`ru`,`de`,`nl`,`fr` | Cache key и язык label; при отсутствии перевода provider может вернуть local name |

**200 demo fixture:** координаты взяты из node 1, название предлагаемое учебное.

```json
{
  "data_pack": "dev-mini",
  "query": "Учебный терминал",
  "provider": "demo-catalog",
  "candidates": [{
    "id": "demo:dev-mini:1",
    "label": "Учебный терминал A · синтетический объект",
    "lat": 29.75,
    "lon": -95.4,
    "source": {"provider":"demo-catalog","object_id":"1","attribution":"Freight Disruption Radar synthetic fixture","attribution_url":null},
    "coverage": "inside",
    "synthetic": true
  }]
}
```

**200 Photon normalization fixture:** искусственный provider response для проверки формата, **не проверенный реальный адрес/OSM object**. В рабочий набор Houston заменить результатом проверки №1.

```json
{
  "data_pack": "osm-houston-downtown",
  "query": "Fixture Houston address",
  "provider": "photon",
  "candidates": [{
    "id": "photon:N:123456",
    "label": "Fixture Houston address, Houston, US",
    "lat": 29.753,
    "lon": -95.371,
    "source": {"provider":"photon","object_id":"N:123456","attribution":"© OpenStreetMap contributors","attribution_url":"https://www.openstreetmap.org/copyright"},
    "coverage": "inside",
    "synthetic": false
  }]
}
```

`synthetic=false` в последнем fixture означает категорию данных provider, а не подтверждение истинности тестового адреса; filename/описание обязательно маркируют fixture. Для UI разработки предпочтительнее demo fixture выше, чтобы не выдавать тестовую строку за адрес.

| Response поле | Тип / обязательность / ограничения | Назначение |
|---|---|---|
| `data_pack`, `query`, `provider` | string, обяз.; provider enum выше | Echo нормализованного запроса и выбранного backend provider |
| `candidates` | array 0…limit, обяз. | Порядок provider сохраняется после безопасного dedupe; нет автоматического выбора |
| `candidate.id`, `label` | непустые string, обяз., id≤256, label≤500 | Opaque identity и безопасный plain-text label; HTML не рендерить |
| `lat`, `lon` | Coordinate scalars, обяз. | Исходная точка кандидата, ещё не snapped point |
| `source` | object, обяз.: provider string, object_id string, attribution string, attribution_url string/null | Provenance; для Photon OSM type/id в string без потери int64; URL только известная attribution link |
| `coverage` | enum `inside`,`outside`,`unknown`, обяз. | Bbox eligibility, не route validation. Для corridor inside всё ещё требует resolve |
| `synthetic` | bool, обяз. | Demo всегда true; реальные providers не смешивать с каталогом |

В draft выбирается **bbox-filter** для real pack: Photon получает backend-controlled bbox; дополнительно post-filter. Outside candidates наружу не выдаются, поле `outside` оставлено для альтернативного согласуемого UX и fixtures; если выбрано показывать outside — №2 явно disabled candidate. До согласования outside не selectable. Если после фильтра пусто, вернуть 200 `candidates:[]` — это отсутствие кандидатов в территории, а не сбой сервиса.

**200 empty:** тот же request с `q=zzzz-no-such-demo-object`:

```json
{"data_pack":"dev-mini","query":"zzzz-no-such-demo-object","provider":"demo-catalog","candidates":[]}
```

**422 invalid:** `GET /api/v1/geocoding/search?data_pack=dev-mini&q=ab`:

```json
{"error":{"code":"invalid_request","message":"Query must contain 3 to 200 characters","details":{"reason_code":"invalid_query","field":"q"},"request_id":"w17-search-422"}}
```

**429:** тот же допустимый search, backend limiter или upstream Photon throttling; ответ с `Retry-After: 2`:

```json
{"error":{"code":"rate_limited","message":"Address search is temporarily rate limited","details":{"reason_code":"provider_rate_limited","provider":"photon","retry_after_seconds":2},"request_id":"w17-search-429"}}
```

**503 timeout:** `GET /api/v1/geocoding/search?data_pack=osm-houston-downtown&q=Fixture%20Houston%20address`:

```json
{"error":{"code":"service_unavailable","message":"Address service is unavailable; use coordinates or retry","details":{"reason_code":"geocoder_timeout","provider":"photon","retryable":true},"request_id":"w17-search-503"}}
```

Другие 503 reasons: `geocoder_unavailable` (connection/5xx), `geocoder_bad_response` (malformed/oversized payload), `geocoder_not_configured` (retryable=false). Не маскировать ни один из них как empty 200. Unknown pack →404, provider не вызывается. На 429/503 выбранные ранее валидные координаты не уничтожать, новый поиск имеет отдельный status.
