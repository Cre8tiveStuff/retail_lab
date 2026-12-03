"""Pure DataFrame -> DataFrame functions.

Every function takes a DataFrame and returns a DataFrame and performs no I/O.
That gives you three things:
  1. They chain with DataFrame.transform(), so pipelines read top-to-bottom.
  2. They unit-test with tiny in-memory DataFrames (no tables, no workspace).
  3. The same functions are reused by the job (main.py) and by the
     Lakeflow Declarative Pipeline (src/retail_pipeline).
"""
from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def drop_invalid_orders(df: DataFrame) -> DataFrame:
    """Remove rows with null customer or non-positive quantity."""
    return df.where(F.col("customer_id").isNotNull() & (F.col("quantity") > 0))


def normalize_country(df: DataFrame) -> DataFrame:
    """Trim + upper-case country codes; empty -> 'UNKNOWN'."""
    c = F.upper(F.trim(F.col("country")))
    return df.withColumn(
        "country", F.when(c.isNull() | (c == ""), F.lit("UNKNOWN")).otherwise(c)
    )


def parse_order_date(df: DataFrame) -> DataFrame:
    """Convert the raw ISO timestamp string to a DATE column."""
    return df.withColumn("order_date", F.to_date(F.col("order_ts"))).drop("order_ts")


def add_revenue(df: DataFrame) -> DataFrame:
    return df.withColumn("revenue", F.col("quantity") * F.col("unit_price"))


def dedupe_orders(df: DataFrame) -> DataFrame:
    return df.dropDuplicates(["order_id"])


def with_min_quantity(min_qty: int):
    """Parameterised transform. Returns a closure for use with .transform().

    PySpark 3.3+ also supports passing args directly:
        df.transform(filter_min_quantity, 5)
    """
    def _inner(df: DataFrame) -> DataFrame:
        return df.where(F.col("quantity") >= min_qty)
    return _inner


def filter_min_quantity(df: DataFrame, min_qty: int) -> DataFrame:
    return df.where(F.col("quantity") >= min_qty)


def clean_orders(raw: DataFrame) -> DataFrame:
    """Silver logic: the full chain using DataFrame.transform."""
    return (
        raw.transform(drop_invalid_orders)
           .transform(dedupe_orders)
           .transform(normalize_country)
           .transform(parse_order_date)
           .transform(add_revenue)
           .select("order_id", "customer_id", "order_date", "quantity",
                   "unit_price", "country", "revenue")
    )


def daily_revenue(clean: DataFrame) -> DataFrame:
    """Gold logic: revenue per day per country."""
    return (
        clean.groupBy("order_date", "country")
             .agg(F.count("*").alias("orders"), F.sum("revenue").alias("revenue"))
    )
