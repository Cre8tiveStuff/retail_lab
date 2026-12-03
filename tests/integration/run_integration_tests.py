"""Integration test. Runs as the last job task against the real tables.

The job fails (non-zero exit / exception) if the data is wrong, which blocks
promotion in CI and shows up as a failed task you can inspect and repair.
"""
import sys

from pyspark.sql import SparkSession
from pyspark.testing import assertSchemaEqual, assertDataFrameEqual

from retail_etl import schemas


def main(catalog: str, schema: str):
    spark = SparkSession.builder.getOrCreate()
    fq = f"{catalog}.{schema}"

    silver = spark.read.table(f"{fq}.orders_silver")
    gold = spark.read.table(f"{fq}.daily_revenue")

    # 1. Schema contract
    assertSchemaEqual(silver.schema, schemas.CLEAN_ORDERS, ignoreNullable=True)
    assertSchemaEqual(gold.schema, schemas.DAILY_REVENUE, ignoreNullable=True)

    # 2. Data quality
    assert silver.where("customer_id IS NULL OR quantity <= 0").count() == 0, "invalid rows leaked"
    assert silver.count() == silver.select("order_id").distinct().count(), "duplicates found"

    # 3. Job output == pipeline output (same transforms, two engines)
    pipe_gold = spark.read.table(f"{fq}.daily_revenue_p").drop("refreshed_at")
    assertDataFrameEqual(gold, pipe_gold)

    print("All integration checks passed")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
