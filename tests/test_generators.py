from datetime import date, timedelta
from decimal import Decimal

import pyarrow as pa
import pytest
from conftest import END, START
from faker import Faker

from create_fake_data.config import CATEGORIES, SIGNUP_LEAD_DAYS
from create_fake_data.generators import (
    generate_customers,
    generate_orders,
    generate_products,
)

DAYS = (END - START).days + 1


def _seeded(seed: int) -> Faker:
    instance = Faker()
    instance.seed_instance(seed)
    return instance


def _build(seed: int) -> tuple[pa.Table, pa.Table, pa.Table]:
    fake = _seeded(seed)
    customers = generate_customers(fake, 20, START, END)
    products = generate_products(fake, 10)
    orders = generate_orders(fake, customers, products, 50, START, END)
    return customers, products, orders


def _orders(fake, customers, products, n=50, start=START, end=END) -> pa.Table:
    return generate_orders(fake, customers, products, n, start, end)


# customers


def test_customers_ids_and_count(customers):
    assert customers.num_rows == 20
    assert customers["customer_id"].to_pylist() == list(range(1, 21))


def test_customers_emails_unique_and_signup_in_range(customers):
    emails = customers["email"].to_pylist()
    assert len(set(emails)) == len(emails)
    earliest = START - timedelta(days=SIGNUP_LEAD_DAYS)
    for signup in customers["signup_date"].to_pylist():
        assert earliest <= signup <= END


def test_first_customer_signs_up_by_start_date(fake):
    for _ in range(20):
        customers = generate_customers(fake, 5, START, END)
        assert customers["signup_date"][0].as_py() <= START


def test_customers_start_after_end_raises(fake):
    with pytest.raises(ValueError):
        generate_customers(fake, 5, END, START)


# products


def test_products_ids_and_count(products):
    assert products.num_rows == 10
    assert products["product_id"].to_pylist() == list(range(1, 11))


def test_products_categories_and_prices(products):
    assert set(products["category"].to_pylist()) <= set(CATEGORIES)
    for price in products["price"].to_pylist():
        assert price > 0
        assert price == price.quantize(Decimal("0.01"))


# orders


def test_orders_ids_and_count(fake, customers, products):
    orders = _orders(fake, customers, products)
    assert orders.num_rows == 50
    assert orders["order_id"].to_pylist() == list(range(1, 51))


def test_orders_are_in_time_order(fake, customers, products):
    timestamps = _orders(fake, customers, products, 200)["order_ts"].to_pylist()
    assert timestamps == sorted(timestamps)


def test_every_day_has_an_order(fake, customers, products):
    orders = _orders(fake, customers, products, DAYS)
    dates = {ts.date() for ts in orders["order_ts"].to_pylist()}
    assert len(dates) == DAYS
    assert all(START <= d <= END for d in dates)


def test_extra_orders_stay_in_range_and_keep_every_day(fake, customers, products):
    orders = _orders(fake, customers, products, 200)
    dates = {ts.date() for ts in orders["order_ts"].to_pylist()}
    assert len(dates) == DAYS
    assert all(START <= d <= END for d in dates)


def test_orders_reference_parents(fake, customers, products):
    orders = _orders(fake, customers, products)
    assert set(orders["customer_id"].to_pylist()) <= set(
        customers["customer_id"].to_pylist()
    )
    assert set(orders["product_id"].to_pylist()) <= set(
        products["product_id"].to_pylist()
    )


def test_orders_amounts(fake, customers, products):
    orders = _orders(fake, customers, products)
    prices = dict(
        zip(
            products["product_id"].to_pylist(),
            products["price"].to_pylist(),
            strict=True,
        )
    )
    for row in orders.to_pylist():
        assert 1 <= row["quantity"] <= 5
        assert row["unit_price"] == prices[row["product_id"]]
        assert row["total_amount"] == row["unit_price"] * row["quantity"]


def test_orders_not_before_signup(fake, customers, products):
    orders = _orders(fake, customers, products, 200)
    signups = dict(
        zip(
            customers["customer_id"].to_pylist(),
            customers["signup_date"].to_pylist(),
            strict=True,
        )
    )
    for row in orders.to_pylist():
        order_date: date = row["order_ts"].date()
        assert signups[row["customer_id"]] <= order_date <= END


def test_orders_status_mix(fake, customers, products):
    orders = _orders(fake, customers, products, 500)
    statuses = orders["status"].to_pylist()
    assert set(statuses) == {"completed", "cancelled", "returned"}
    assert statuses.count("completed") > len(statuses) / 2


def test_single_day_range(fake):
    day = date(2025, 6, 15)
    customers = generate_customers(fake, 5, day, day)
    products = generate_products(fake, 3)
    orders = _orders(fake, customers, products, 4, day, day)
    assert orders.num_rows == 4
    assert {ts.date() for ts in orders["order_ts"].to_pylist()} == {day}


# determinism


def test_same_seed_gives_equal_tables():
    first, second = _build(7), _build(7)
    assert all(a.equals(b) for a, b in zip(first, second, strict=True))


def test_different_seed_gives_different_tables():
    first, second = _build(7), _build(8)
    assert not any(a.equals(b) for a, b in zip(first, second, strict=True))


# errors


@pytest.mark.parametrize("n", [0, -1])
def test_non_positive_n_raises(fake, customers, products, n):
    with pytest.raises(ValueError):
        generate_customers(fake, n, START, END)
    with pytest.raises(ValueError):
        generate_products(fake, n)
    with pytest.raises(ValueError):
        _orders(fake, customers, products, n)


def test_empty_parent_tables_raise(fake, customers, products):
    with pytest.raises(ValueError):
        _orders(fake, customers.slice(0, 0), products, 40)
    with pytest.raises(ValueError):
        _orders(fake, customers, products.slice(0, 0), 40)


def test_fewer_orders_than_days_raises(fake, customers, products):
    with pytest.raises(ValueError, match=str(DAYS)):
        _orders(fake, customers, products, DAYS - 1)


def test_start_after_end_raises(fake, customers, products):
    with pytest.raises(ValueError):
        _orders(fake, customers, products, 50, END, START)


def test_no_customer_signed_up_by_start_raises(fake, customers, products):
    late = customers.set_column(
        customers.schema.get_field_index("signup_date"),
        "signup_date",
        pa.array([END] * customers.num_rows, type=pa.date32()),
    )
    with pytest.raises(ValueError, match="signed up"):
        _orders(fake, late, products)
