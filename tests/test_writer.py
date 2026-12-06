import pyarrow.parquet as pq

from create_fake_data.writer import write_table


def test_write_table_roundtrip(tmp_path, customers):
    path = tmp_path / "nested" / "x.parquet"
    result = write_table(customers, path)
    assert result == path
    assert pq.read_table(path).equals(customers)
    assert pq.read_table(path).schema == customers.schema
