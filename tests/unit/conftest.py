import os
import pytest
from pyspark.sql import SparkSession


@pytest.fixture(scope="session")
def spark():
    """Local SparkSession for fast unit tests (no workspace needed).

    To run the same tests against your workspace instead, install
    databricks-connect and replace this fixture with:
        from databricks.connect import DatabricksSession
        return DatabricksSession.builder.serverless().getOrCreate()
    """
    os.environ.setdefault("PYSPARK_PYTHON", "python3")
    s = (SparkSession.builder.master("local[1]")
         .appName("retail_etl_tests")
         .config("spark.sql.shuffle.partitions", "1")
         .config("spark.ui.enabled", "false")
         .getOrCreate())
    yield s
    s.stop()
