# create-fake-data

Generate fake store data (customers, products, and orders) with [Faker](https://faker.readthedocs.io/) and [PyArrow](https://arrow.apache.org/docs/python/).

The tables are written as Parquet files with Iceberg-friendly schemas. The same seed always produces the same files.

Clone or fork this repository to use.

## Project layout

```text
src/create_fake_data/
├── __init__.py      # Exposes main(), the console script entry point
├── config.py        # Defaults, default date range, categories, status weights
├── schemas.py       # PyArrow schemas for the three tables
├── generators.py    # Build each table from a Faker instance (no I/O)
├── writer.py        # Write a table to a zstd-compressed Parquet file
└── cli.py           # Parse options, generate the tables, write the files
tests/
├── conftest.py      # Seeded Faker, a 30-day date range, and small sample tables
├── test_generators.py
├── test_schemas.py
├── test_writer.py
└── test_cli.py
```

## Requirements

- Python 3.14 or later
- [uv](https://docs.astral.sh/uv/)

## Install

```bash
uv sync
```

## Quick start

```bash
uv run create-fake-data
```

The command writes three Parquet files and prints one line per table:

```text
customers: 100 rows -> data/customers.parquet
products: 20 rows -> data/products.parquet
orders: 500 rows -> data/orders.parquet
```

By default, the orders cover every day from 2025-01-01 to 2025-12-31.

## Options

| Option         | Default      | Description                                  |
| -------------- | ------------ | -------------------------------------------- |
| `--customers`  | `100`        | Number of customers to generate.             |
| `--products`   | `20`         | Number of products to generate.              |
| `--orders`     | `500`        | Number of orders to generate. Must be at least the number of days from `--start-date` to `--end-date`. |
| `--start-date` | `2025-01-01` | First day of orders, in `YYYY-MM-DD` format. |
| `--end-date`   | `2025-12-31` | Last day of orders, in `YYYY-MM-DD` format. Orders are placed on this day too. |
| `--seed`       | `42`         | Seed for the random data. Same seed, same data. |
| `--output-dir` | `data`       | Directory for the Parquet files. It is created if it does not exist. |

Each count must be at least 1. `--start-date` must be on or before
`--end-date`. If an option is invalid, the command prints a usage error and
exits with code 2 without writing any files.

Examples:

```bash
uv run create-fake-data --customers 1000 --products 50 --orders 5000 --seed 7 --output-dir out
```

Two years of daily orders (730 days, about 50 orders per day):

```bash
uv run create-fake-data --customers 5000 --products 100 --orders 36500 --start-date 2025-01-01 --end-date 2026-12-31
```

## Output tables

All columns are non-nullable. Files are compressed with zstd.

1. `orders.customer_id` refers to `customers.customer_id`.
2. `orders.product_id` refers to `products.product_id`.

### `customers.parquet`

| Column        | Type     | Description                               |
| ------------- | -------- | ----------------------------------------- |
| `customer_id` | `int64`  | Customer ID. Sequential, starting at 1.   |
| `first_name`  | `string` | First name.                               |
| `last_name`   | `string` | Last name.                                |
| `email`       | `string` | Email address. Unique across customers.   |
| `city`        | `string` | City.                                     |
| `country`     | `string` | Country.                                  |
| `signup_date` | `date32` | Date the customer signed up.              |

### `products.parquet`

| Column         | Type                | Description                            |
| -------------- | ------------------- | -------------------------------------- |
| `product_id`   | `int64`             | Product ID. Sequential, starting at 1. |
| `product_name` | `string`            | Product name, such as a color plus a word. |
| `category`     | `string`            | Product category.                      |
| `price`        | `decimal128(10, 2)` | Price of one unit.                     |

### `orders.parquet`

| Column         | Type                | Description                                      |
| -------------- | ------------------- | ------------------------------------------------ |
| `order_id`     | `int64`             | Order ID. Sequential, starting at 1.             |
| `customer_id`  | `int64`             | Customer who placed the order.                   |
| `product_id`   | `int64`             | Product that was ordered.                        |
| `order_ts`     | `timestamp[us]`     | When the order was placed. No time zone. Rows are in `order_ts` order. |
| `quantity`     | `int32`             | Number of units ordered.                         |
| `unit_price`   | `decimal128(10, 2)` | Product price at order time.                     |
| `total_amount` | `decimal128(12, 2)` | `unit_price * quantity`.                         |
| `status`       | `string`            | `completed`, `cancelled`, or `returned`.         |

## Data rules

- IDs are sequential, starting at 1.
- Emails are unique.
- Orders are daily. Every day from `--start-date` to `--end-date` has at
  least one order. The remaining orders are assigned to random days, so the
  count per day varies.
- Each order has a random time within its day. Orders are sorted by `order_ts`,
  and `order_id` follows that order.
- Order dates fall between `--start-date` and `--end-date`. The defaults are
  2025-01-01 and 2025-12-31.
- `signup_date` falls between `SIGNUP_LEAD_DAYS` (365) days before
  `--start-date` and `--end-date`. This gives day 1 an existing customer base.
- Customer 1 signs up on or before `--start-date`, so the first day always has
  a customer who can order.
- Product categories are `Electronics`, `Books`, `Clothing`, `Home`, and `Sports`.
- Prices are between 5.00 and 500.00.
- Quantity is between 1 and 5.
- `total_amount` equals `unit_price * quantity`.
- An order is never placed before its customer's `signup_date`.
- Order status is chosen with these weights:

  | Status      | Weight |
  | ----------- | ------ |
  | `completed` | 85%    |
  | `cancelled` | 8%     |
  | `returned`  | 7%     |

  Most orders complete. A few are cancelled or returned, so the Part 2 dashboard
  has something to show for each status.

## Reproducibility

The same `--seed` and counts produce identical files. Three rules in the code
make this work:

- The Faker instance is seeded on its own with `seed_instance`. The global
  `Faker.seed()` is not used.
- All randomness goes through that Faker instance. The code does not use the
  `random` module directly.
- Dates are fixed (`DEFAULT_START_DATE` and `DEFAULT_END_DATE` in `config.py`,
  or the values you pass). Relative dates such as "today" would change the data
  from day to day.

## Reading the data

```python
import pyarrow.parquet as pq

orders = pq.read_table("data/orders.parquet")
print(orders.schema)
print(orders.group_by("status").aggregate([("order_id", "count")]))
```

Output with the default settings:

```text
order_id: int64 not null
customer_id: int64 not null
product_id: int64 not null
order_ts: timestamp[us] not null
quantity: int32 not null
unit_price: decimal128(10, 2) not null
total_amount: decimal128(12, 2) not null
status: string not null
pyarrow.Table
status: string not null
order_id_count: int64
----
status: [["completed","returned","cancelled"]]
order_id_count: [[424,44,32]]
```

## Iceberg notes

The schemas use types that map directly to Iceberg types:

| PyArrow             | Iceberg             |
| ------------------- | ------------------- |
| `int64`             | `long`              |
| `int32`             | `int`               |
| `string`            | `string`            |
| `date32`            | `date`              |
| `timestamp[us]`     | `timestamp`         |
| `decimal128(p, s)`  | `decimal(p, s)`     |

- Money columns are decimals, not floats, so amounts stay exact.
- Non-nullable columns map to Iceberg required fields.

This project does not write to an Iceberg catalog. To do that, use
[PyIceberg](https://py.iceberg.apache.org/) with these tables.

## Development

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .   # use `uv run ruff format .` to fix formatting
```

The tests cover:

- Schemas: generated tables match the declared schemas and have no nulls.
- Generators: row counts, sequential IDs, unique emails, signup window,
  categories, prices, quantities, `total_amount`, foreign keys, order dates,
  time order, one or more orders on every day, and the status mix.
- Reproducibility: the same seed gives equal tables, and different seeds do not.
- Errors: `ValueError` for counts below 1, empty parent tables, a start date
  after the end date, fewer orders than days, and no customer signed up by the
  start date.
- Writer: a Parquet file round-trips with its schema intact.
- CLI: the three files are written with the right row counts, the date options
  set the order range, two runs with the same seed match, and invalid options
  exit with code 2.

## License

MIT. See [LICENSE](LICENSE).
