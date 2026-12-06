from datetime import date

import pyarrow.parquet as pq
import pytest

from create_fake_data import main

COUNTS = {"customers": 5, "products": 3, "orders": 12}


def _run(output_dir, *extra: str) -> None:
    main(
        [
            "--customers", "5",
            "--products", "3",
            "--orders", "12",
            "--seed", "99",
            "--start-date", "2025-02-01",
            "--end-date", "2025-02-12",
            "--output-dir", str(output_dir),
            *extra,
        ]
    )  # fmt: skip


def test_main_writes_three_files(tmp_path):
    _run(tmp_path)
    for name, rows in COUNTS.items():
        assert pq.read_table(tmp_path / f"{name}.parquet").num_rows == rows


def test_main_is_reproducible(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    _run(first)
    _run(second)
    for name in COUNTS:
        a = pq.read_table(first / f"{name}.parquet")
        b = pq.read_table(second / f"{name}.parquet")
        assert a.equals(b)


def test_date_options_set_the_order_range(tmp_path):
    _run(tmp_path)
    orders = pq.read_table(tmp_path / "orders.parquet")
    dates = sorted({ts.date() for ts in orders["order_ts"].to_pylist()})
    assert dates[0] == date(2025, 2, 1)
    assert dates[-1] == date(2025, 2, 12)
    assert len(dates) == 12


@pytest.mark.parametrize(
    "args",
    [
        ["--start-date", "2025-13-01"],
        ["--start-date", "not-a-date"],
        ["--start-date", "2025-03-01", "--end-date", "2025-02-01"],
        ["--orders", "12", "--start-date", "2025-01-01", "--end-date", "2025-01-13"],
        ["--orders", "0"],
    ],
)
def test_bad_options_exit_with_usage_error(tmp_path, args):
    with pytest.raises(SystemExit) as excinfo:
        main([*args, "--output-dir", str(tmp_path)])
    assert excinfo.value.code == 2
