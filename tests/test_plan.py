"""Tests for usage parsing and the tiering recommendations."""

import os
import unittest

from tiering.model import Policy, RateTable, ReportError, UsageRecord, load_rates, load_usage
from tiering.plan import (
    ALREADY_OPTIMAL,
    BELOW_MINIMUM_SIZE,
    KEEP_STANDARD_FREQUENT_ACCESS,
    MOVE_TO_ARCHIVE,
    MOVE_TO_INFREQUENT_ACCESS,
    TINY_OBJECTS,
    UNKNOWN_CLASS,
    build_plan,
)

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "..", "samples")
RATES = RateTable()
POLICY = Policy()


def record(bucket="b", storage_class="Standard", size_gb=100.0, objects=1000, accesses=0):
    return UsageRecord(bucket=bucket, storage_class=storage_class, size_gb=size_gb, objects=objects, accesses_last_30d=accesses)


def plan_for(*records):
    return build_plan(records, RATES, POLICY)


class UsageRecordTest(unittest.TestCase):
    def test_average_object_size(self):
        self.assertAlmostEqual(record(size_gb=1.0, objects=1024).avg_object_size_mb, 1.0)

    def test_zero_objects_has_no_average(self):
        self.assertEqual(record(objects=0).avg_object_size_mb, 0.0)

    def test_missing_column_is_rejected(self):
        with self.assertRaises(ReportError):
            UsageRecord.from_row({"bucket": "b", "storage_class": "Standard"})

    def test_non_numeric_field_is_rejected(self):
        with self.assertRaises(ReportError):
            UsageRecord.from_row(
                {"bucket": "b", "storage_class": "Standard", "size_gb": "big", "objects": "1", "accesses_last_30d": "0"}
            )

    def test_the_sample_report_loads_eight_buckets(self):
        records = load_usage(os.path.join(SAMPLES, "usage.csv"))
        self.assertEqual(len(records), 8)
        self.assertEqual(records[0].bucket, "audit-logs-archive")


class RateTableTest(unittest.TestCase):
    def test_defaults_cover_every_class(self):
        for storage_class in ("Standard", "InfrequentAccess", "Archive"):
            self.assertIn(storage_class, RATES.storage)

    def test_an_unknown_class_is_rejected(self):
        with self.assertRaises(ReportError):
            RateTable.from_dict({"storage": {"Glacier": 0.004}})

    def test_a_negative_rate_is_rejected(self):
        with self.assertRaises(ReportError):
            RateTable.from_dict({"storage": {"Standard": -1}})

    def test_the_sample_rate_table_loads(self):
        rates = load_rates(os.path.join(SAMPLES, "rates.json"))
        self.assertAlmostEqual(rates.storage["Archive"], 0.0026)

    def test_a_missing_rate_file_is_an_error(self):
        with self.assertRaises(ReportError):
            load_rates("/nonexistent/rates.json")


class PolicyTest(unittest.TestCase):
    def test_archive_threshold_cannot_exceed_ia_threshold(self):
        with self.assertRaises(ReportError):
            Policy(ia_max_accesses=1, archive_max_accesses=5).validate()

    def test_negative_minimum_size_is_rejected(self):
        with self.assertRaises(ReportError):
            Policy(min_size_gb=-1).validate()


class RecommendationTest(unittest.TestCase):
    def test_untouched_bucket_moves_to_archive(self):
        plan = plan_for(record(size_gb=1000, objects=10000, accesses=0))
        item = plan.recommendations[0]
        self.assertEqual(item.code, MOVE_TO_ARCHIVE)
        self.assertEqual(item.target_class, "Archive")
        self.assertAlmostEqual(item.monthly_savings, round(1000 * (0.0255 - 0.0026), 4))

    def test_low_access_bucket_moves_to_infrequent_access(self):
        plan = plan_for(record(size_gb=1000, objects=10000, accesses=2))
        item = plan.recommendations[0]
        self.assertEqual(item.code, MOVE_TO_INFREQUENT_ACCESS)
        self.assertEqual(item.target_class, "InfrequentAccess")

    def test_frequently_read_bucket_stays_standard(self):
        plan = plan_for(record(size_gb=1000, objects=10000, accesses=400))
        self.assertEqual(plan.recommendations[0].code, KEEP_STANDARD_FREQUENT_ACCESS)
        self.assertEqual(plan.monthly_savings, 0.0)

    def test_a_bucket_already_in_archive_is_left_alone(self):
        plan = plan_for(record(storage_class="Archive", accesses=0))
        self.assertEqual(plan.recommendations[0].code, ALREADY_OPTIMAL)

    def test_an_ia_bucket_with_no_access_moves_to_archive(self):
        plan = plan_for(record(storage_class="InfrequentAccess", size_gb=500, objects=5000, accesses=0))
        item = plan.recommendations[0]
        self.assertEqual(item.code, MOVE_TO_ARCHIVE)
        self.assertAlmostEqual(item.monthly_savings, round(500 * (0.01 - 0.0026), 4))

    def test_tiny_objects_are_not_moved(self):
        # 100 GB across a million objects averages about 100 KB
        plan = plan_for(record(size_gb=100, objects=1000000, accesses=0))
        self.assertEqual(plan.recommendations[0].code, TINY_OBJECTS)

    def test_a_bucket_under_the_size_floor_is_skipped(self):
        plan = plan_for(record(size_gb=0.5, objects=10, accesses=0))
        self.assertEqual(plan.recommendations[0].code, BELOW_MINIMUM_SIZE)

    def test_an_unknown_class_is_reported_without_a_move(self):
        plan = plan_for(record(storage_class="Glacier", accesses=0))
        item = plan.recommendations[0]
        self.assertEqual(item.code, UNKNOWN_CLASS)
        self.assertEqual(item.target_class, "Glacier")
        self.assertEqual(item.monthly_savings, 0.0)

    def test_retrieval_cost_reduces_the_saving(self):
        plan = plan_for(record(size_gb=100, objects=100, accesses=1))
        item = plan.recommendations[0]
        self.assertEqual(item.code, MOVE_TO_INFREQUENT_ACCESS)
        # one access reads a 1 GB object, so 1 GB of IA retrieval at 0.01 is charged
        self.assertLess(item.monthly_savings, round(100 * (0.0255 - 0.01), 4))

    def test_totals_add_up(self):
        plan = plan_for(
            record(bucket="a", size_gb=1000, objects=10000, accesses=0),
            record(bucket="b", size_gb=1000, objects=10000, accesses=0),
        )
        self.assertAlmostEqual(plan.monthly_savings, round(2 * 1000 * (0.0255 - 0.0026), 2))
        self.assertAlmostEqual(plan.annual_savings, round(plan.monthly_savings * 12, 2))

    def test_by_code_groups_recommendations(self):
        plan = plan_for(
            record(bucket="a", size_gb=1000, objects=10000, accesses=0),
            record(bucket="b", size_gb=1000, objects=10000, accesses=400),
        )
        self.assertEqual(len(plan.by_code(MOVE_TO_ARCHIVE)), 1)
        self.assertEqual(len(plan.by_code(KEEP_STANDARD_FREQUENT_ACCESS)), 1)

    def test_the_sample_report_produces_the_measured_savings(self):
        plan = build_plan(load_usage(os.path.join(SAMPLES, "usage.csv")), load_rates(os.path.join(SAMPLES, "rates.json")), POLICY)
        self.assertEqual(len(plan.recommendations), 8)
        self.assertAlmostEqual(plan.monthly_savings, 112.74)
        self.assertAlmostEqual(plan.annual_savings, 1352.88)
        self.assertEqual(len(plan.by_code(MOVE_TO_ARCHIVE)), 3)
        self.assertEqual(len(plan.by_code(MOVE_TO_INFREQUENT_ACCESS)), 1)


if __name__ == "__main__":
    unittest.main()
