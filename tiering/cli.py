"""Command line entry point: ``python -m tiering.cli samples/usage.csv``."""

from __future__ import annotations

import argparse
import json
import sys

from .model import ReportError, load_rates, load_usage
from .plan import ALREADY_OPTIMAL, KEEP_STANDARD_FREQUENT_ACCESS, build_plan

EXIT_OK = 0
EXIT_MISSED_SAVINGS = 1
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tier-optimizer",
        description="Recommend Object Storage storage-class moves from a usage report.",
    )
    parser.add_argument("usage", help="usage report CSV")
    parser.add_argument("--rates", help="rate table JSON")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument(
        "--min-savings",
        type=float,
        default=0.0,
        metavar="AMOUNT",
        help="exit non-zero when monthly savings are below this amount (default: 0)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.min_savings < 0:
        parser.error("--min-savings cannot be negative")
    try:
        records = load_usage(args.usage)
        rates = load_rates(args.rates)
    except ReportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    from .model import Policy

    plan = build_plan(records, rates, Policy())
    moves = tuple(
        item for item in plan.recommendations if item.code not in (ALREADY_OPTIMAL, KEEP_STANDARD_FREQUENT_ACCESS)
    )

    if args.format == "json":
        print(
            json.dumps(
                {
                    "buckets": len(plan.records),
                    "current_monthly_cost": plan.current_monthly_cost,
                    "monthly_savings": plan.monthly_savings,
                    "annual_savings": plan.annual_savings,
                    "recommendations": [
                        {
                            "bucket": item.bucket,
                            "code": item.code,
                            "current_class": item.current_class,
                            "target_class": item.target_class,
                            "current_monthly_cost": item.current_monthly_cost,
                            "target_monthly_cost": item.target_monthly_cost,
                            "monthly_savings": item.monthly_savings,
                            "reason": item.reason,
                        }
                        for item in plan.recommendations
                    ],
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        print(f"buckets             {len(plan.records)}")
        print(f"current spend       {plan.current_monthly_cost:.2f} per month")
        print(f"monthly savings     {plan.monthly_savings:.2f}")
        print(f"annual savings      {plan.annual_savings:.2f}")
        print("")
        for item in plan.recommendations:
            print(f"[{item.code:<32}] {item.bucket:<24} {item.current_class} -> {item.target_class}  save {item.monthly_savings:.2f}/mo")
            print(f"    {item.reason}")
        if not moves:
            print("no class moves recommended")

    return EXIT_MISSED_SAVINGS if plan.monthly_savings < args.min_savings else EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
