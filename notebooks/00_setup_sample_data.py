# Databricks notebook source
# MAGIC %md
# MAGIC ### Setup: create schema + volume and land a small sample orders CSV.
# MAGIC Reads the job parameters `catalog` and `schema`.

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "retail_dev")
catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {catalog}.{schema}.landing")

# COMMAND ----------

csv = """order_id,customer_id,order_ts,quantity,unit_price,country
1,C001,2026-11-01T10:00:00,2,10.00,us
2,C002,2026-11-01T11:30:00,1,25.50, US
3,,2026-11-01T12:00:00,3,5.00,CA
4,C003,2026-11-02T09:15:00,0,99.99,CA
5,C004,2026-11-02T14:45:00,4,12.25,ca
5,C004,2026-11-02T14:45:00,4,12.25,ca
6,C005,2026-11-02T16:00:00,1,100.00,
"""
dbutils.fs.mkdirs(f"/Volumes/{catalog}/{schema}/landing/orders")
dbutils.fs.put(f"/Volumes/{catalog}/{schema}/landing/orders/orders_001.csv", csv, overwrite=True)
print("Sample data landed.")
