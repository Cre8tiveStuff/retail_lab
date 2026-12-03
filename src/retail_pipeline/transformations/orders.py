"""Pipeline source. Reuses the same tested transforms as the wheel job.

`from pyspark import pipelines as dp` is the current API.
The legacy `import dlt` with @dlt.table still works.
"""
from pyspark import pipelines as dp
from pyspark.sql import functions as F

from retail_etl.schemas import RAW_ORDERS
from retail_etl.transforms import clean_orders, daily_revenue


@dp.table(name="orders_bronze_p", comment="Raw orders via Auto Loader")
def orders_bronze_p():
    path = spark.conf.get("retail.source_path")  # noqa: F821 (spark is injected)
    return (
        spark.readStream.format("cloudFiles")    # noqa: F821
        .option("cloudFiles.format", "csv")
        .option("header", True)
        .schema(RAW_ORDERS)
        .load(path)
    )


@dp.materialized_view(name="orders_silver_p")
@dp.expect_or_drop("valid_order_id", "order_id IS NOT NULL")
def orders_silver_p():
    return clean_orders(spark.read.table("orders_bronze_p"))  # noqa: F821


@dp.materialized_view(name="daily_revenue_p")
def daily_revenue_p():
    return daily_revenue(spark.read.table("orders_silver_p")).withColumn(  # noqa: F821
        "refreshed_at", F.current_timestamp()
    )
