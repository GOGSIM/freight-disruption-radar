"""Data-pack manifest v0 model and loader."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


INT64_MAX = (2**63) - 1


class ManifestSource(BaseModel):
    id: str
    upstream_version: str
    url: str | None = None
    sha256: str | None = Field(default=None, min_length=64, max_length=64)

    @field_validator("id", "upstream_version")
    @classmethod
    def require_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value


class DataPackManifest(BaseModel):
    name: str
    version: int = Field(ge=1, le=INT64_MAX)
    type: Literal["synthetic", "real"]
    graph_version: str | None = None
    spatial_scope: str
    temporal_scope: str
    sources: list[ManifestSource]
    notes: str | None = None

    @field_validator("name", "spatial_scope", "temporal_scope")
    @classmethod
    def require_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("graph_version")
    @classmethod
    def require_graph_version_content(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("must not be blank")
        return value


def load_manifest(path: str | Path) -> DataPackManifest:
    manifest_path = Path(path)
    data = _load_yaml_mapping(manifest_path)
    return DataPackManifest.model_validate(data)


def _load_yaml_mapping(path: Path) -> dict[str, Any]:
    try:
        import yaml
    except ModuleNotFoundError:
        return _load_bootstrap_yaml_subset(path)

    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"Manifest must be a mapping: {path}")
    return loaded


def _load_bootstrap_yaml_subset(path: Path) -> dict[str, Any]:
    """Parse the small dev-mini YAML subset when PyYAML is unavailable locally."""
    result: dict[str, Any] = {}
    current_list_key: str | None = None
    current_item: dict[str, Any] | None = None

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.rstrip()
        if not line or line.lstrip().startswith("#"):
            continue

        if not line.startswith(" ") and ":" in line:
            key, raw_value = line.split(":", 1)
            key = key.strip()
            value = raw_value.strip()
            if value:
                result[key] = _parse_scalar(value)
                current_list_key = None
            else:
                result[key] = []
                current_list_key = key
            continue

        if current_list_key and line.strip().startswith("- "):
            item_text = line.strip()[2:]
            key, raw_value = item_text.split(":", 1)
            current_item = {key.strip(): _parse_scalar(raw_value.strip())}
            result[current_list_key].append(current_item)
            continue

        if current_item is not None and ":" in line:
            key, raw_value = line.strip().split(":", 1)
            current_item[key.strip()] = _parse_scalar(raw_value.strip())
            continue

        raise ValueError(f"Unsupported manifest YAML line: {raw_line}")

    return result


def _parse_scalar(value: str) -> Any:
    if value in {"null", "~"}:
        return None
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.isdigit():
        return int(value)
    return value
