"""Base ETL provider contracts for Week 1 foundations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Literal

from pydantic import BaseModel, Field


class ValidationIssue(BaseModel):
    code: str
    message: str
    field: str | None = None
    severity: Literal["error", "warning"] = "error"


class ValidationResult(BaseModel):
    issues: list[ValidationIssue] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)


class LoadResult(BaseModel):
    inserted_count: int = 0
    updated_count: int = 0
    skipped_count: int = 0


class ProviderRunResult(BaseModel):
    provider: str
    extracted_count: int = 0
    normalized_count: int = 0
    validation: ValidationResult = Field(default_factory=ValidationResult)
    load: LoadResult = Field(default_factory=LoadResult)


class BaseProvider(ABC):
    """Provider pipeline contract: extract, validate, normalize, load, provenance."""

    name: str

    def __init__(self, name: str | None = None) -> None:
        self.name = name or self.__class__.__name__

    @abstractmethod
    def extract(self) -> Any:
        """Read raw source data."""

    @abstractmethod
    def validate(self, raw_data: Any) -> ValidationResult:
        """Validate raw source data before normalization."""

    @abstractmethod
    def normalize(self, raw_data: Any) -> Any:
        """Convert raw source data to project-normalized records."""

    @abstractmethod
    def load(self, normalized_data: Any) -> LoadResult:
        """Load normalized records into the target storage."""

    def record_provenance(self) -> dict[str, Any]:
        """Return provenance metadata collected by this provider run."""
        return {"provider": self.name}

    def run(self) -> ProviderRunResult:
        raw_data = self.extract()
        validation = self.validate(raw_data)
        if not validation.ok:
            return ProviderRunResult(provider=self.name, validation=validation)

        normalized_data = self.normalize(raw_data)
        load_result = self.load(normalized_data)
        return ProviderRunResult(
            provider=self.name,
            extracted_count=_safe_count(raw_data),
            normalized_count=_safe_count(normalized_data),
            validation=validation,
            load=load_result,
        )


def _safe_count(value: Any) -> int:
    try:
        return len(value)
    except TypeError:
        return 1 if value is not None else 0

