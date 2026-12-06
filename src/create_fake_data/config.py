"""Constants for the fake store data."""

from datetime import date
from types import MappingProxyType
from typing import Final

DEFAULT_SEED: Final = 42
DEFAULT_CUSTOMERS: Final = 100
DEFAULT_PRODUCTS: Final = 20
DEFAULT_ORDERS: Final = 500

DEFAULT_START_DATE: Final = date(2025, 1, 1)
DEFAULT_END_DATE: Final = date(2025, 12, 31)

# Customers may sign up this many days before the start date, so a customer
# base already exists on day 1.
SIGNUP_LEAD_DAYS: Final = 365

CATEGORIES: Final = ("Electronics", "Books", "Clothing", "Home", "Sports")

# status -> weight; most orders complete, a few are cancelled or returned
ORDER_STATUS_WEIGHTS: Final = MappingProxyType(
    {"completed": 0.85, "cancelled": 0.08, "returned": 0.07}
)
