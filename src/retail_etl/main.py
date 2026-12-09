"""Entry point for the python_wheel_task (see resources/retail_job.yml).

Parameters arrive as CLI args. Job parameters such as {{job.parameters.catalog}}
are passed through, which means a *repair run* or *run now* can override them
without redeploying the bundle.
"""
import argparse
import logging

from pyspark.sql import SparkSession

from retail_etl.schemas import RAW_ORDERS
from retail_etl.transforms import clean_orders, daily_revenue

log = logging.getLogger("retail_etl")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def parse_args(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--catalog", required=True)
    p.add_argument("--schema", required=True)
    p.add_argument("--source", default="/Volumes/{catalog}/{schema}/landing/orders/")
    p.add_argument("--fail", default="false",
                   help="Set to 'true' to force a failure (used to demonstrate job repair)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    spark = SparkSession.builder.getOrCreate()
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {args.catalog}.{args.schema}")

    source = args.source.format(catalog=args.catalog, schema=args.schema)
    log.info("Reading raw orders from %s", source)
    raw = spark.read.schema(RAW_ORDERS).option("header", True).csv(source)

    if args.fail.lower() == "true":
        # Deliberate failure for testing `databricks jobs repair-run` with a parameter override.
        raise RuntimeError("Forced failure (--fail true). Repair the run with fail=false.")

    silver = clean_orders(raw)
    silver.write.mode("overwrite").saveAsTable(f"{args.catalog}.{args.schema}.orders_silver")

    gold = daily_revenue(silver)
    gold.write.mode("overwrite").saveAsTable(f"{args.catalog}.{args.schema}.daily_revenue")
    log.info("Wrote %s rows to daily_revenue", gold.count())


if __name__ == "__main__":
    main()
