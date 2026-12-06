from datetime import date

import pyarrow as pa
import pytest
from faker import Faker

from create_fake_data.generators import generate_customers, generate_products

START = date(2025, 3, 1)
END = date(2025, 3, 30)  # 30 days


@pytest.fixture
def fake() -> Faker:
    instance = Faker()
    instance.seed_instance(1234)
    return instance


@pytest.fixture
def customers(fake: Faker) -> pa.Table:
    return generate_customers(fake, 20, START, END)


@pytest.fixture
def products(fake: Faker) -> pa.Table:
    return generate_products(fake, 10)
