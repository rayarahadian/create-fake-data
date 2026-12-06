"""Command-line entry point that wires generators and writer together."""

import argparse
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

from create_fake_data.config import (
    DEFAULT_CUSTOMERS,
    DEFAULT_END_DATE,
    DEFAULT_ORDERS,
    DEFAULT_PRODUCTS,
    DEFAULT_SEED,
    DEFAULT_START_DATE,
)
from create_fake_data.generators import (
    generate_customers,
    generate_orders,
    generate_products,
)
from create_fake_data.writer import write_table


def _positive_int(value: str) -> int:
    """Parse an integer that is at least 1."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not an integer") from None
    if number < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {number}")
    return number


def _iso_date(value: str) -> date:
    """Parse a date written as YYYY-MM-DD."""
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{value!r} is not a valid date; use YYYY-MM-DD"
        ) from None


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse and check command-line arguments."""
    parser = argparse.ArgumentParser(description="Generate fake store data.")
    parser.add_argument("--customers", type=_positive_int, default=DEFAULT_CUSTOMERS)
    parser.add_argument("--products", type=_positive_int, default=DEFAULT_PRODUCTS)
    parser.add_argument("--orders", type=_positive_int, default=DEFAULT_ORDERS)
    parser.add_argument("--start-date", type=_iso_date, default=DEFAULT_START_DATE)
    parser.add_argument("--end-date", type=_iso_date, default=DEFAULT_END_DATE)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output-dir", type=Path, default=Path("data"))
    args = parser.parse_args(argv)

    if args.start_date > args.end_date:
        parser.error(
            f"--start-date ({args.start_date}) must be on or before "
            f"--end-date ({args.end_date})"
        )
    days = (args.end_date - args.start_date) // timedelta(days=1) + 1
    if args.orders < days:
        parser.error(
            f"--orders must be at least {days} "
            f"(one per day from {args.start_date} to {args.end_date})"
        )
    return args


def main(argv: list[str] | None = None) -> None:
    """Generate the three tables and write them as Parquet files."""
    args = _parse_args(argv)
    fake = Faker()
    fake.seed_instance(args.seed)

    customers = generate_customers(fake, args.customers, args.start_date, args.end_date)
    products = generate_products(fake, args.products)
    orders = generate_orders(
        fake, customers, products, args.orders, args.start_date, args.end_date
    )

    tables = {"customers": customers, "products": products, "orders": orders}
    for name, table in tables.items():
        path = write_table(table, args.output_dir / f"{name}.parquet")
        print(f"{name}: {table.num_rows} rows -> {path}")
