"""Unit tests: assertDataFrameEqual, assertSchemaEqual, DataFrame.transform."""
import datetime as dt
from decimal import Decimal

import pytest
from pyspark.errors import PySparkAssertionError
from pyspark.sql.types import StructField, StructType, StringType
from pyspark.testing import assertDataFrameEqual, assertSchemaEqual

from retail_etl import schemas
from retail_etl.transforms import (
    add_revenue, clean_orders, daily_revenue, drop_invalid_orders,
    filter_min_quantity, normalize_country, with_min_quantity,
)

RAW_ROWS = [
    (1, "C001", "2026-11-01T10:00:00", 2, Decimal("10.00"), "us"),
    (2, "C002", "2026-11-01T11:30:00", 1, Decimal("25.50"), " US"),
    (3, None,   "2026-11-01T12:00:00", 3, Decimal("5.00"), "CA"),   # null customer -> dropped
    (4, "C003", "2026-11-02T09:15:00", 0, Decimal("99.99"), "CA"),  # qty 0 -> dropped
    (5, "C004", "2026-11-02T14:45:00", 4, Decimal("12.25"), "ca"),
    (5, "C004", "2026-11-02T14:45:00", 4, Decimal("12.25"), "ca"),  # duplicate
    (6, "C005", "2026-11-02T16:00:00", 1, Decimal("100.00"), ""),   # empty -> UNKNOWN
]


@pytest.fixture
def raw(spark):
    return spark.createDataFrame(RAW_ROWS, schemas.RAW_ORDERS)


# ---------- single transforms ----------------------------------------------
def test_drop_invalid_orders(spark, raw):
    actual = raw.transform(drop_invalid_orders).select("order_id")
    expected = spark.createDataFrame([(1,), (2,), (5,), (5,), (6,)], "order_id long")
    # Row order is ignored by default (checkRowOrder=False)
    assertDataFrameEqual(actual, expected)


def test_normalize_country(spark):
    df = spark.createDataFrame([(" us",), ("Ca",), ("",), (None,)], "country string")
    expected = spark.createDataFrame([("US",), ("CA",), ("UNKNOWN",), ("UNKNOWN",)], "country string")
    assertDataFrameEqual(df.transform(normalize_country), expected)


def test_add_revenue_with_rows(spark, raw):
    # assertDataFrameEqual also accepts a list of Rows as `expected`
    from pyspark.sql import Row
    actual = raw.where("order_id = 1").transform(add_revenue).select("revenue")
    assertDataFrameEqual(actual, [Row(revenue=Decimal("20.00"))])


def test_parameterised_transform(spark, raw):
    a = raw.transform(filter_min_quantity, 3).select("order_id")   # Spark 3.3+ arg passing
    b = raw.transform(with_min_quantity(3)).select("order_id")     # closure style
    assertDataFrameEqual(a, b)
    assertDataFrameEqual(a, spark.createDataFrame([(3,), (5,), (5,)], "order_id long"))


# ---------- schema tests -----------------------------------------------------
def test_clean_orders_schema(raw):
    assertSchemaEqual(clean_orders(raw).schema, schemas.CLEAN_ORDERS)


def test_daily_revenue_schema(raw):
    assertSchemaEqual(daily_revenue(clean_orders(raw)).schema, schemas.DAILY_REVENUE)


def test_schema_mismatch_is_detected():
    a = StructType([StructField("x", StringType(), True)])
    b = StructType([StructField("y", StringType(), True)])
    with pytest.raises(PySparkAssertionError):
        assertSchemaEqual(a, b)


# ---------- end-to-end chain -------------------------------------------------
def test_daily_revenue_end_to_end(spark, raw):
    actual = raw.transform(clean_orders).transform(daily_revenue)
    expected = spark.createDataFrame(
        [
            (dt.date(2026, 11, 1), "US", 2, Decimal("45.50")),
            (dt.date(2026, 11, 2), "CA", 1, Decimal("49.00")),
            (dt.date(2026, 11, 2), "UNKNOWN", 1, Decimal("100.00")),
        ],
        schemas.DAILY_REVENUE,
    )
    assertDataFrameEqual(actual, expected)


def test_float_tolerance(spark):
    # rtol/atol let float comparisons pass despite rounding noise
    a = spark.createDataFrame([(0.1 + 0.2,)], "v double")
    b = spark.createDataFrame([(0.3,)], "v double")
    assertDataFrameEqual(a, b, rtol=1e-6)


def test_row_order_can_be_enforced(spark):
    a = spark.createDataFrame([(1,), (2,)], "v int")
    b = spark.createDataFrame([(2,), (1,)], "v int")
    assertDataFrameEqual(a, b)  # passes: order ignored
    with pytest.raises(PySparkAssertionError):
        assertDataFrameEqual(a, b, checkRowOrder=True)
