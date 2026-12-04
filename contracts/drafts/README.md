# W17 API drafts — участник №3, День 1

Статус: **draft, не согласовано**. Эти файлы не добавляют endpoints и не меняют текущий OpenAPI. Все ответы — fixtures, не наблюдение live среды.

После Д1 подготовлена реализация-кандидат Д2: [текущее поведение API](../../docs/api/geocoding.md) и Pydantic → OpenAPI. Данный каталог сохраняет историю предложений; он не подтверждает согласование участниками или принятие thresholds. Координатные policies включаются только явной server config.

- [Capabilities](w17-capabilities.md)
- [Search](w17-geocoding.md)
- [Resolve и совместимость](w17-route-endpoints.md)
- [Конфигурация и передача](w17-config-handoff.md)

JSON находятся в `examples/`, статус HTTP указан в имени для ошибок. `photon-synthetic-fixture-search` — вымышленный provider payload, а не проверенный адрес. EU/Houston thresholds остаются гипотезами.

### 6.1 Общие правила

- JSON objects новых request/response моделей: `extra=forbid`; никаких необъявленных полей. В словаре «обяз.» означает присутствует, даже если допускает null; «опц.» — можно опустить с указанным default.
- Coordinate: object с обязательными **числовыми** `lat` и `lon`; конечные значения, lat ∈ [−90,90], lon ∈ [−180,180]. Новые модели отвергают bool, NaN/Infinity и numeric strings; усиление текущего Coordinate обсуждается как совместимость отдельно. GeoJSON/MapLibre — `[lon,lat]`.
- Новый network release ID — canonical decimal string, положительный signed int64; node/edge/physical IDs — canonical signed int64 strings, допускают 0 и отрицательные. Не UUID и не JS Number. Candidate ID — opaque namespaced string, **не router node ID**.
- Все ошибки используют действующий `ApiErrorEnvelope`: `error.code`, `message`, `details`, `request_id`; `X-Request-ID` соответствует body. Сохранить lowercase текущие общие codes; машинная специализация — `details.reason_code`. Для нового 429 расширить mapping/OpenAPI в последующей реализации явно, иначе текущий handler даст `http_error`.
- Причина: object `{code: string, message: string}`. Программная логика по code; message можно локализовать. Никаких DB URLs, exception internals или полного upstream response.
- Удачный resolve не вычисляет путь, не обещает связность и не сохраняет scenario/result. Search не даёт разрешение на маршрут. Повторная backend validation обязательна.
