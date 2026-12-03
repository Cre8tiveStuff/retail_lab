"""Expected schemas. Tests compare against these with assertSchemaEqual."""
from pyspark.sql.types import (
    DateType, DecimalType, IntegerType, LongType, StringType, StructField, StructType,
)

RAW_ORDERS = StructType([
    StructField("order_id", LongType(), False),
    StructField("customer_id", StringType(), True),
    StructField("order_ts", StringType(), True),   # raw ISO string
    StructField("quantity", IntegerType(), True),
    StructField("unit_price", DecimalType(10, 2), True),
    StructField("country", StringType(), True),
])

CLEAN_ORDERS = StructType([
    StructField("order_id", LongType(), False),
    StructField("customer_id", StringType(), True),
    StructField("order_date", DateType(), True),
    StructField("quantity", IntegerType(), True),
    StructField("unit_price", DecimalType(10, 2), True),
    StructField("country", StringType(), True),
    StructField("revenue", DecimalType(21, 2), True),
])

DAILY_REVENUE = StructType([
    StructField("order_date", DateType(), True),
    StructField("country", StringType(), True),
    StructField("orders", LongType(), False),
    StructField("revenue", DecimalType(31, 2), True),
])
