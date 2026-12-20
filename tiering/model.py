"""Usage records, the rate table and the tiering policy."""

from __future__ import annotations

import csv
import json
from collections.abc import Mapping as MappingABC
from dataclasses import dataclass, field
from pathlib import Path

CLASSES = ("Standard", "InfrequentAccess", "Archive")
REQUIRED_COLUMNS = ("bucket", "storage_class", "size_gb", "objects", "accesses_last_30d")


class ReportError(ValueError):
    """Raised when the usage report or rate table cannot be read."""


@dataclass(frozen=True)
class UsageRecord:
    bucket: str
    storage_class: str
    size_gb: float
    objects: int
    accesses_last_30d: int

    @property
    def avg_object_size_mb(self) -> float:
        if self.objects <= 0:
            return 0.0
        return (self.size_gb * 1024) / self.objects

    @classmethod
    def from_row(cls, row: MappingABC) -> "UsageRecord":
        missing = [column for column in REQUIRED_COLUMNS if str(row.get(column) or "").strip() == ""]
        if missing:
            raise ReportError(f"usage row is missing {', '.join(missing)}")
        try:
            return cls(
                bucket=str(row["bucket"]).strip(),
                storage_class=str(row["storage_class"]).strip(),
                size_gb=float(row["size_gb"]),
                objects=int(float(row["objects"])),
                accesses_last_30d=int(float(row["accesses_last_30d"])),
            )
        except ValueError as exc:
            raise ReportError(f"usage row for {row.get('bucket')!r} has a non-numeric field: {exc}") from exc


@dataclass(frozen=True)
class RateTable:
    """Per GB-month rates and per GB retrieval rates, in the report's currency."""

    storage: Mapping[str, float] = field(
        default_factory=lambda: {"Standard": 0.0255, "InfrequentAccess": 0.0100, "Archive": 0.0026}
    )
    retrieval: Mapping[str, float] = field(
        default_factory=lambda: {"Standard": 0.0, "InfrequentAccess": 0.0100, "Archive": 0.0300}
    )
    minimum_billable_object_kb: int = 128

    @classmethod
    def from_dict(cls, raw: object) -> "RateTable":
        if not isinstance(raw, MappingABC):
            raise ReportError("the rate table must be a JSON object")
        storage = raw.get("storage") or {}
        retrieval = raw.get("retrieval") or {}
        if not isinstance(storage, MappingABC) or not isinstance(retrieval, MappingABC):
            raise ReportError("storage and retrieval must be objects")
        for name, table in (("storage", storage), ("retrieval", retrieval)):
            for storage_class, rate in table.items():
                if storage_class not in CLASSES:
                    raise ReportError(f"{name} rate for unknown class {storage_class!r}")
                if float(rate) < 0:
                    raise ReportError(f"{name} rate for {storage_class} cannot be negative")
        return cls(
            storage={key: float(value) for key, value in (storage or {"Standard": 0.0255, "InfrequentAccess": 0.01, "Archive": 0.0026}).items()},
            retrieval={key: float(value) for key, value in (retrieval or {"Standard": 0.0, "InfrequentAccess": 0.01, "Archive": 0.03}).items()},
            minimum_billable_object_kb=int(raw.get("minimum_billable_object_kb") or 128),
        )


@dataclass(frozen=True)
class Policy:
    """When a bucket becomes a candidate for a colder class."""

    ia_max_accesses: int = 2
    archive_max_accesses: int = 0
    min_size_gb: float = 1.0
    min_object_size_kb: int = 128

    def validate(self) -> None:
        if self.archive_max_accesses > self.ia_max_accesses:
            raise ReportError("archive_max_accesses cannot exceed ia_max_accesses")
        if self.min_size_gb < 0:
            raise ReportError("min_size_gb cannot be negative")

    @classmethod
    def from_dict(cls, raw: object) -> "Policy":
        if raw is None:
            return cls()
        if not isinstance(raw, MappingABC):
            raise ReportError("the policy must be a JSON object")
        policy = cls(
            ia_max_accesses=int(raw.get("ia_max_accesses", 2)),
            archive_max_accesses=int(raw.get("archive_max_accesses", 0)),
            min_size_gb=float(raw.get("min_size_gb", 1.0)),
            min_object_size_kb=int(raw.get("min_object_size_kb", 128)),
        )
        policy.validate()
        return policy


def load_usage(path: str | Path) -> tuple[UsageRecord, ...]:
    try:
        handle = Path(path).open(newline="", encoding="utf-8")
    except FileNotFoundError as exc:
        raise ReportError(f"usage report not found: {path}") from exc
    with handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        missing = [column for column in REQUIRED_COLUMNS if column not in fieldnames]
        if missing:
            raise ReportError(f"usage report header is missing {', '.join(missing)}")
        records = []
        for line_number, row in enumerate(reader, start=2):
            try:
                records.append(UsageRecord.from_row(row))
            except ReportError as exc:
                raise ReportError(f"{path}:{line_number}: {exc}") from exc
    return tuple(records)


def load_rates(path: str | Path | None) -> RateTable:
    if not path:
        return RateTable()
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ReportError(f"rate table not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ReportError(f"rate table is not valid JSON: {exc}") from exc
    return RateTable.from_dict(raw)
