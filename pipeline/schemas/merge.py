"""Stage 3's result: the merged record, the field comparisons and the gate."""

from __future__ import annotations

from dataclasses import dataclass

CRITICAL = 'critical'
MINOR = 'minor'
NORMAL = 'Normal'
ABNORMAL = 'Abnormal'


@dataclass(frozen=True)
class MergedField:
    value: object
    source_doc: int
    also_in: list[int]


@dataclass(frozen=True)
class FieldComparison:
    field: str
    severity: str
    consistent: bool
    values: dict[int, object]
    note: str


@dataclass(frozen=True)
class MergeResult:
    merged: dict[str, MergedField]
    comparisons: list[FieldComparison]
    missing_required: list[str]

    @property
    def critical_contradictions(self) -> list[FieldComparison]:
        found = [c for c in self.comparisons if c.severity == CRITICAL and not c.consistent]
        return found

    @property
    def minor_contradictions(self) -> list[FieldComparison]:
        found = [c for c in self.comparisons if c.severity == MINOR and not c.consistent]
        return found

    def value(self, field: str, default=None):
        merged = self.merged.get(field)
        value = merged.value if merged is not None else default
        return value
