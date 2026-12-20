"""Turn usage records into class recommendations and a savings estimate."""

from __future__ import annotations

from dataclasses import dataclass

from .model import CLASSES, Policy, RateTable, UsageRecord

ALREADY_OPTIMAL = "ALREADY_OPTIMAL"
MOVE_TO_INFREQUENT_ACCESS = "MOVE_TO_INFREQUENT_ACCESS"
MOVE_TO_ARCHIVE = "MOVE_TO_ARCHIVE"
KEEP_STANDARD_FREQUENT_ACCESS = "KEEP_STANDARD_FREQUENT_ACCESS"
TINY_OBJECTS = "TINY_OBJECTS_MINIMUM_BILLING"
UNKNOWN_CLASS = "UNKNOWN_STORAGE_CLASS"
BELOW_MINIMUM_SIZE = "BELOW_MINIMUM_SIZE"


@dataclass(frozen=True)
class Recommendation:
    bucket: str
    current_class: str
    target_class: str
    code: str
    reason: str
    current_monthly_cost: float
    target_monthly_cost: float

    @property
    def monthly_savings(self) -> float:
        return round(self.current_monthly_cost - self.target_monthly_cost, 4)


@dataclass(frozen=True)
class Plan:
    recommendations: tuple[Recommendation, ...]
    records: tuple[UsageRecord, ...]
    policy: Policy
    rates: RateTable

    def by_code(self, code: str) -> tuple[Recommendation, ...]:
        return tuple(item for item in self.recommendations if item.code == code)

    @property
    def monthly_savings(self) -> float:
        return round(sum(max(0.0, item.monthly_savings) for item in self.recommendations), 2)

    @property
    def annual_savings(self) -> float:
        return round(self.monthly_savings * 12, 2)

    @property
    def current_monthly_cost(self) -> float:
        return round(sum(item.current_monthly_cost for item in self.recommendations), 2)


def build_plan(records: tuple[UsageRecord, ...], rates: RateTable, policy: Policy) -> Plan:
    recommendations = tuple(_recommend(record, rates, policy) for record in records)
    return Plan(recommendations=recommendations, records=records, policy=policy, rates=rates)


def _monthly_cost(size_gb: float, storage_class: str, rates: RateTable) -> float:
    rate = rates.storage.get(storage_class, rates.storage.get("Standard", 0.0))
    return round(size_gb * rate, 4)


def _retrieval_cost(record: UsageRecord, target_class: str, rates: RateTable) -> float:
    """Approximate retrieval: assume each access reads the whole object once."""

    if record.objects <= 0:
        return 0.0
    accessed_gb = (record.size_gb / record.objects) * record.accesses_last_30d
    return round(accessed_gb * rates.retrieval.get(target_class, 0.0), 4)


def _recommend(record: UsageRecord, rates: RateTable, policy: Policy) -> Recommendation:
    current_cost = _monthly_cost(record.size_gb, record.storage_class, rates)

    if record.storage_class not in CLASSES:
        return Recommendation(
            bucket=record.bucket,
            current_class=record.storage_class,
            target_class=record.storage_class,
            code=UNKNOWN_CLASS,
            reason=f"storage class {record.storage_class!r} is not one of {', '.join(CLASSES)}",
            current_monthly_cost=current_cost,
            target_monthly_cost=current_cost,
        )

    if record.size_gb < policy.min_size_gb:
        return Recommendation(
            bucket=record.bucket,
            current_class=record.storage_class,
            target_class=record.storage_class,
            code=BELOW_MINIMUM_SIZE,
            reason=f"{record.size_gb} GB is below the {policy.min_size_gb} GB planning floor",
            current_monthly_cost=current_cost,
            target_monthly_cost=current_cost,
        )

    if record.avg_object_size_mb * 1024 < policy.min_object_size_kb:
        return Recommendation(
            bucket=record.bucket,
            current_class=record.storage_class,
            target_class=record.storage_class,
            code=TINY_OBJECTS,
            reason=(
                f"average object is {record.avg_object_size_mb * 1024:.0f} KB, under the "
                f"{policy.min_object_size_kb} KB minimum billing unit, so a colder class would not save"
            ),
            current_monthly_cost=current_cost,
            target_monthly_cost=current_cost,
        )

    target = "Standard"
    if record.accesses_last_30d <= policy.archive_max_accesses:
        target = "Archive"
    elif record.accesses_last_30d <= policy.ia_max_accesses:
        target = "InfrequentAccess"

    if target == "Standard" or CLASSES.index(target) <= CLASSES.index(record.storage_class):
        code = ALREADY_OPTIMAL if record.storage_class != "Standard" else KEEP_STANDARD_FREQUENT_ACCESS
        reason = (
            f"{record.accesses_last_30d} accesses in 30 days keeps this in {record.storage_class}"
            if record.storage_class == "Standard"
            else f"already in {record.storage_class} and colder classes are not justified by {record.accesses_last_30d} accesses"
        )
        return Recommendation(
            bucket=record.bucket,
            current_class=record.storage_class,
            target_class=record.storage_class,
            code=code,
            reason=reason,
            current_monthly_cost=current_cost,
            target_monthly_cost=current_cost,
        )

    target_cost = round(_monthly_cost(record.size_gb, target, rates) + _retrieval_cost(record, target, rates), 4)
    code = MOVE_TO_ARCHIVE if target == "Archive" else MOVE_TO_INFREQUENT_ACCESS
    return Recommendation(
        bucket=record.bucket,
        current_class=record.storage_class,
        target_class=target,
        code=code,
        reason=f"{record.accesses_last_30d} accesses in 30 days and {record.size_gb} GB fit {target}",
        current_monthly_cost=current_cost,
        target_monthly_cost=target_cost,
    )
