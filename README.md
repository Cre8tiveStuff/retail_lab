# retail_lab

[![CI/CD](https://github.com/Cre8tiveStuff/retail_lab/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/Cre8tiveStuff/retail_lab/actions/workflows/ci-cd.yml)

An end-to-end Databricks data engineering project, defined as code with **Declarative Automation Bundles** (formerly Databricks Asset Bundles) and deployed through **GitHub Actions** to dev, staging and production.

It ingests raw retail orders, cleans them and aggregates daily revenue twice: in a **wheel-based serverless job** and in a **Lakeflow Spark Declarative Pipeline**. Both use the same tested transformation code, and an integration test checks that their outputs match.

## Highlights

- **One bundle, three environments.** `dev`, `staging` and `prod` targets in `databricks.yml`, with per-target schemas and resource names.
- **Reusable, testable code.** Pure `DataFrame → DataFrame` transforms in a Python package, chained with `DataFrame.transform` and built into a wheel on every deploy.
- **Tests at two levels.** Unit tests with PySpark's `assertDataFrameEqual` and `assertSchemaEqual` run in CI. An integration test runs as the last job task against real tables.
- **CI/CD with a quality gate.** Every push to `main` is tested and validated, then deployed to staging and run end to end. Only a passing staging run is promoted to production.
- **Operations tooling.** The same job and pipeline monitoring through the Databricks CLI, Python SDK, REST API and system tables, including job repair with parameter overrides.

## Architecture

```
GitHub (pull request) ──► CI: pytest + bundle validate
        │ merge to main
        ▼
 bundle deploy -t staging ──► run job: setup → etl (wheel) → pipeline refresh → integration test
        │ passes
        ▼
 bundle deploy -t prod ──► repos update: production Git folder tracks main
```

**The job** (`retail_etl_job_<target>`), all serverless:

| Task | Type | What it does |
|---|---|---|
| `setup_sample_data` | Notebook | Creates the schema and a landing volume, and writes sample orders |
| `etl` | Python wheel | Reads raw CSV, writes `orders_silver` and `daily_revenue` |
| `refresh_pipeline` | Pipeline | Runs the pipeline: `orders_bronze_p` (Auto Loader) → `orders_silver_p` → `daily_revenue_p` |
| `integration_test` | Python file | Checks schemas and data quality, and that job output equals pipeline output |

## Project layout

```
retail_lab/
├── databricks.yml                 # bundle root: artifacts, variables, targets
├── resources/
│   ├── retail_job.yml             # serverless multi-task job
│   └── retail_pipeline.yml        # Lakeflow Spark Declarative Pipeline (root_path: ../src)
├── src/
│   ├── retail_etl/                # Python package, built into a wheel
│   │   ├── transforms.py          # pure, chainable DataFrame transforms
│   │   ├── schemas.py             # expected schemas (data contracts)
│   │   └── main.py                # wheel entry point
│   └── retail_pipeline/transformations/orders.py   # pipeline tables, reusing retail_etl
├── notebooks/00_setup_sample_data.py
├── tests/
│   ├── unit/                      # pytest with a local SparkSession
│   └── integration/               # runs as the last job task
├── monitoring/                    # CLI, SDK, REST and SQL monitoring scripts
├── docs/DEPENDENCIES.md           # library install troubleshooting
└── .github/workflows/ci-cd.yml    # CI/CD pipeline
```

## Prerequisites

- Python 3.10+ and Java 17+ (for local PySpark tests)
- [Databricks CLI](https://docs.databricks.com/dev-tools/cli/install.html) v1.30.0+ (CI pins v1.30.0)
- A Databricks workspace with Unity Catalog and serverless compute
- `jq` (used by `monitoring/monitor_cli.sh`)

## Quick start

```bash
git clone https://github.com/Cre8tiveStuff/retail_lab.git
cd retail_lab
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

pytest -v                                         # unit tests, no workspace needed

databricks auth login --host https://<your-workspace>.cloud.databricks.com
databricks bundle validate                        # target dev by default
databricks bundle deploy
databricks bundle run retail_job
```

Results land in `workspace.retail_dev`. To write to another catalog, add `--var catalog=<name>` to `deploy` and `run`.

## Environments

| Target | Mode | Schema | Resource names | Deployed by |
|---|---|---|---|---|
| `dev` (default) | development | `retail_dev` | `[dev <user>] …_dev`, schedules paused | Developers, locally |
| `staging` | default | `retail_staging` | `…_staging` | CI, on push to `main` |
| `prod` | production (branch `main` only) | `retail_prod` | `…_prod` | CI, after staging passes |

Resource names include `${bundle.target}`, so all environments can share one workspace without name conflicts. For production, set `run_as` to a service principal (see the comments in `databricks.yml`).

## CI/CD

`.github/workflows/ci-cd.yml`:

| Trigger | Jobs |
|---|---|
| Pull request to `main` | `test` (pytest + wheel build) → `validate` (`bundle validate` for staging and prod) |
| Push to `main` | `test` → `validate` → `deploy-staging` (deploy + run the job) → `deploy-prod` (deploy + update the production Git folder) |

**Setup:**
1. Add repository secrets `DATABRICKS_HOST` and `DATABRICKS_TOKEN`. For production, prefer a service principal with OIDC federation over a personal access token.
2. Optional: add required reviewers to the GitHub `production` environment for a manual approval gate.
3. Optional: create the production Git folder that CI keeps on `main`:
   ```bash
   databricks repos create https://github.com/Cre8tiveStuff/retail_lab gitHub --path /Workspace/Shared/retail_lab_prod
   ```

## Operations

**Run with a parameter override** (no redeploy):
```bash
databricks bundle run retail_job --params fail=true      # forces the etl task to fail
```

**Diagnose:**
```bash
bash monitoring/monitor_cli.sh                           # runs, task states, error output, pipeline events
python monitoring/monitor_sdk.py --job-name retail_etl_job --pipeline-name retail_pipeline
```
`monitoring/monitor_rest.sh` and `monitoring/system_tables.sql` cover the same checks through the REST API and system tables.

**Repair** (re-runs only the failed and downstream tasks, in the same run):
```bash
databricks jobs repair-run --json '{"run_id": <RUN_ID>, "rerun_all_failed_tasks": true, "job_parameters": {"fail": "false"}}'
```

## Troubleshooting

- **Library or import errors:** see [`docs/DEPENDENCIES.md`](docs/DEPENDENCIES.md) for where each compute type declares dependencies, plus a symptom → cause → fix table.
- **Pipeline `ModuleNotFoundError`:** the pipeline's `root_path` is added to `sys.path`. It points at `../src`, so `retail_etl` imports without being installed.
- **`409 RESOURCE_CONFLICT` on deploy:** a resource name is already used in the workspace. Keep `${bundle.target}` in resource names.
- **Pipeline errors:** read the pipeline event log (`databricks pipelines list-pipeline-events <id> --filter "level='ERROR'"`). The job's task output only points there.

## Clean up

```bash
databricks bundle destroy               # dev
databricks bundle destroy -t staging
databricks bundle destroy -t prod
```
