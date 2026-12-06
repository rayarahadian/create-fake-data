import pyarrow as pa
from conftest import END, START

from create_fake_data.generators import generate_orders
from create_fake_data.schemas import (
    CUSTOMERS_SCHEMA,
    ORDERS_SCHEMA,
    PRODUCTS_SCHEMA,
)


def _assert_no_nulls(table: pa.Table) -> None:
    assert all(table[name].null_count == 0 for name in table.column_names)


def test_customers_schema(customers):
    assert customers.schema == CUSTOMERS_SCHEMA
    _assert_no_nulls(customers)


def test_products_schema(products):
    assert products.schema == PRODUCTS_SCHEMA
    _assert_no_nulls(products)


def test_orders_schema(fake, customers, products):
    orders = generate_orders(fake, customers, products, 50, START, END)
    assert orders.schema == ORDERS_SCHEMA
    _assert_no_nulls(orders)
