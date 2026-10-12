"""Week 5 hazard API filtering helpers."""

from __future__ import annotations

import math
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from backend.app.schemas import HazardListItem

BBox = tuple[float, float, float, float]


def filter_hazards(
    hazards: list[dict[str, Any]],
    *,
    bbox: str | None = None,
    hazard_type: str | None = None,
    time_from: datetime | None = None,
    time_to: datetime | None = None,
) -> list[dict[str, Any]]:
    parsed_bbox = parse_bbox(bbox) if bbox else None
    normalized_type = hazard_type.strip().lower() if hazard_type and hazard_type.strip() else None
    lower = _coerce_datetime(time_from)
    upper = _coerce_datetime(time_to)
    if lower is not None and upper is not None and lower > upper:
        raise ValueError("time_from must be earlier than or equal to time_to")
    return [
        hazard
        for hazard in hazards
        if _matches_type(hazard, normalized_type)
        and _matches_time(hazard, lower, upper)
        and _matches_bbox(hazard, parsed_bbox)
    ]


def parse_bbox(value: str) -> BBox:
    raw_parts = value.split(",")
    if len(raw_parts) != 4:
        raise ValueError("bbox must contain min_lon,min_lat,max_lon,max_lat")
    try:
        parts = [float(part.strip()) for part in raw_parts]
    except ValueError as exc:
        raise ValueError("bbox coordinates must be numbers") from exc
    if not all(math.isfinite(part) for part in parts):
        raise ValueError("bbox coordinates must be finite")
    min_lon, min_lat, max_lon, max_lat = parts
    if min_lon > max_lon or min_lat > max_lat:
        raise ValueError("bbox minimums must be <= maximums")
    if not (-180 <= min_lon <= 180 and -180 <= max_lon <= 180):
        raise ValueError("bbox longitude values must be between -180 and 180")
    if not (-90 <= min_lat <= 90 and -90 <= max_lat <= 90):
        raise ValueError("bbox latitude values must be between -90 and 90")
    return (min_lon, min_lat, max_lon, max_lat)


def find_hazard_detail(hazards: list[dict[str, Any]], hazard_id: str) -> dict[str, Any] | None:
    for hazard in hazards:
        if hazard.get("id") == hazard_id:
            return hazard
    return None


def _matches_type(hazard: dict[str, Any], hazard_type: str | None) -> bool:
    if hazard_type is None:
        return True
    return str(hazard.get("type", "")).lower() == hazard_type


def _matches_time(
    hazard: dict[str, Any],
    time_from: datetime | None,
    time_to: datetime | None,
) -> bool:
    if time_from is None and time_to is None:
        return True
    start_at = _coerce_datetime(hazard["start_at"])
    end_at = _coerce_datetime(hazard.get("end_at")) or start_at
    lower = time_from or datetime.min.replace(tzinfo=UTC)
    upper = time_to or datetime.max.replace(tzinfo=UTC)
    return start_at <= upper and end_at >= lower


def _matches_bbox(hazard: dict[str, Any], bbox: BBox | None) -> bool:
    if bbox is None:
        return True
    hazard_bbox = _geojson_bbox(hazard["geometry"])
    return _bbox_intersects(hazard_bbox, bbox)


def _coerce_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value)
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _geojson_bbox(geometry: dict[str, Any]) -> BBox:
    coordinates = list(_iter_positions(geometry))
    if not coordinates:
        raise ValueError("hazard geometry has no coordinates")
    for lon, lat in coordinates:
        if not (math.isfinite(lon) and math.isfinite(lat)):
            raise ValueError("hazard geometry coordinates must be finite")
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("hazard geometry coordinates must use WGS84 longitude/latitude")
    lons = [lon for lon, _lat in coordinates]
    lats = [lat for _lon, lat in coordinates]
    return (min(lons), min(lats), max(lons), max(lats))


def _iter_positions(geometry: dict[str, Any]) -> Iterator[tuple[float, float]]:
    geometry_type = geometry.get("type")
    if geometry_type == "Point":
        coordinates = geometry.get("coordinates")
        if not isinstance(coordinates, list) or len(coordinates) < 2:
            raise ValueError("Point geometry must contain a longitude/latitude position")
        lon, lat = coordinates[:2]
        yield float(lon), float(lat)
        return
    if geometry_type in {"LineString", "MultiPoint"}:
        yield from _iter_coordinate_pairs(geometry["coordinates"])
        return
    if geometry_type == "Polygon":
        for ring in geometry["coordinates"]:
            yield from _iter_coordinate_pairs(ring)
        return
    if geometry_type == "MultiPolygon":
        for polygon in geometry["coordinates"]:
            for ring in polygon:
                yield from _iter_coordinate_pairs(ring)
        return
    if geometry_type == "MultiLineString":
        for line in geometry["coordinates"]:
            yield from _iter_coordinate_pairs(line)
        return
    if geometry_type == "GeometryCollection":
        for child in geometry.get("geometries", []):
            yield from _iter_positions(child)
        return
    raise ValueError(f"unsupported hazard geometry type: {geometry_type}")


def _iter_coordinate_pairs(coordinates: list[Any]) -> Iterator[tuple[float, float]]:
    for position in coordinates:
        if not isinstance(position, list) or len(position) < 2:
            raise ValueError("hazard geometry contains an invalid position")
        yield float(position[0]), float(position[1])


def _bbox_intersects(left: BBox, right: BBox) -> bool:
    left_min_lon, left_min_lat, left_max_lon, left_max_lat = left
    right_min_lon, right_min_lat, right_max_lon, right_max_lat = right
    return (
        left_min_lon <= right_max_lon
        and left_max_lon >= right_min_lon
        and left_min_lat <= right_max_lat
        and left_max_lat >= right_min_lat
    )


def to_hazard_list_items(hazards: list[dict[str, Any]]) -> list[HazardListItem]:
    return [HazardListItem.model_validate(item) for item in hazards]
