"""Build the fake tables. Pure functions: no I/O, Faker is injected."""

from bisect import bisect_right
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

import pyarrow as pa
from faker import Faker

from create_fake_data.config import (
    CATEGORIES,
    DEFAULT_END_DATE,
    DEFAULT_START_DATE,
    ORDER_STATUS_WEIGHTS,
    SIGNUP_LEAD_DAYS,
)
from create_fake_data.schemas import (
    CUSTOMERS_SCHEMA,
    ORDERS_SCHEMA,
    PRODUCTS_SCHEMA,
)

_CENT = Decimal("0.01")
_LAST_SECOND_OF_DAY = 24 * 60 * 60 - 1


def _require_positive(n: int) -> None:
    """Raise ValueError unless n is at least 1."""
    if n < 1:
        raise ValueError(f"n must be >= 1, got {n}")


def _require_ordered(start_date: date, end_date: date) -> None:
    """Raise ValueError if start_date is after end_date."""
    if start_date > end_date:
        raise ValueError(
            f"start_date ({start_date}) must be on or before end_date ({end_date})"
        )


def _count_days(start_date: date, end_date: date) -> int:
    """Return the number of days from start_date to end_date, both included."""
    return (end_date - start_date).days + 1


def generate_customers(
    fake: Faker,
    n: int,
    start_date: date = DEFAULT_START_DATE,
    end_date: date = DEFAULT_END_DATE,
) -> pa.Table:
    """Return n customers with sequential IDs and unique emails.

    Signup dates fall between SIGNUP_LEAD_DAYS before start_date and end_date.
    Customer 1 always signs up on or before start_date, so the first day of
    orders has at least one eligible customer.
    """
    _require_positive(n)
    _require_ordered(start_date, end_date)
    signup_start = start_date - timedelta(days=SIGNUP_LEAD_DAYS)
    rows = [
        {
            "customer_id": i,
            "first_name": fake.first_name(),
            "last_name": fake.last_name(),
            "email": fake.unique.email(),
            "city": fake.city(),
            "country": fake.country(),
            "signup_date": fake.date_between(
                signup_start, start_date if i == 1 else end_date
            ),
        }
        for i in range(1, n + 1)
    ]
    return pa.Table.from_pylist(rows, schema=CUSTOMERS_SCHEMA)


def generate_products(fake: Faker, n: int) -> pa.Table:
    """Return n products with sequential IDs and prices between 5 and 500."""
    _require_positive(n)
    rows = [
        {
            "product_id": i,
            "product_name": f"{fake.color_name()} {fake.word().title()}",
            "category": fake.random_element(CATEGORIES),
            "price": _random_price(fake),
        }
        for i in range(1, n + 1)
    ]
    return pa.Table.from_pylist(rows, schema=PRODUCTS_SCHEMA)


def _random_price(fake: Faker) -> Decimal:
    """Return a price between 5.00 and 500.00 with 2 decimals."""
    price = fake.pydecimal(
        left_digits=3, right_digits=2, positive=True, min_value=5, max_value=500
    )
    return price.quantize(_CENT)


def _random_status(fake: Faker) -> str:
    """Pick an order status using the configured weights."""
    statuses = list(ORDER_STATUS_WEIGHTS)
    weights = list(ORDER_STATUS_WEIGHTS.values())
    return fake.random.choices(statuses, weights=weights)[0]


def _orders_per_day(fake: Faker, days: int, n: int) -> list[int]:
    """Split n orders over the days: one per day, the rest at random."""
    counts = [1] * days
    for day_index in fake.random.choices(range(days), k=n - days):
        counts[day_index] += 1
    return counts


def _day_orders(
    fake: Faker,
    day: date,
    count: int,
    eligible_customers: list[dict[str, Any]],
    product_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return count orders for one day, sorted by time, without order IDs."""
    midnight = datetime.combine(day, time.min)
    orders = []
    for _ in range(count):
        customer = fake.random_element(eligible_customers)
        product = fake.random_element(product_rows)
        quantity = fake.random.randint(1, 5)
        orders.append(
            {
                "customer_id": customer["customer_id"],
                "product_id": product["product_id"],
                "order_ts": midnight
                + timedelta(seconds=fake.random.randint(0, _LAST_SECOND_OF_DAY)),
                "quantity": quantity,
                "unit_price": product["price"],
                "total_amount": product["price"] * quantity,
                "status": _random_status(fake),
            }
        )
    return sorted(orders, key=lambda order: order["order_ts"])


def generate_orders(
    fake: Faker,
    customers: pa.Table,
    products: pa.Table,
    n: int,
    start_date: date = DEFAULT_START_DATE,
    end_date: date = DEFAULT_END_DATE,
) -> pa.Table:
    """Return n orders in time order, with at least one order on every day.

    Days run from start_date to end_date, both included, so n must be at least
    the number of days. A customer only orders on or after their signup_date.
    """
    _require_positive(n)
    _require_ordered(start_date, end_date)
    if customers.num_rows == 0 or products.num_rows == 0:
        raise ValueError("customers and products must not be empty")
    days = _count_days(start_date, end_date)
    if n < days:
        raise ValueError(
            f"n must be >= {days} (one order per day from {start_date} "
            f"to {end_date}), got {n}"
        )
    customer_rows = sorted(customers.to_pylist(), key=lambda c: c["signup_date"])
    signups = [c["signup_date"] for c in customer_rows]
    product_rows = products.to_pylist()

    rows: list[dict[str, Any]] = []
    for offset, count in enumerate(_orders_per_day(fake, days, n)):
        day = start_date + timedelta(days=offset)
        eligible_count = bisect_right(signups, day)
        if eligible_count == 0:
            raise ValueError(f"no customer has signed up by {day}")
        rows.extend(
            _day_orders(fake, day, count, customer_rows[:eligible_count], product_rows)
        )
    ordered = [{"order_id": i, **row} for i, row in enumerate(rows, start=1)]
    return pa.Table.from_pylist(ordered, schema=ORDERS_SCHEMA)
