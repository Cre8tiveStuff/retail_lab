# retail_lab: Data Engineer Professional hands-on lab

One small project that covers these exam objectives on Databricks Free Edition:

| Exam objective | Where it lives |
|---|---|
| §1 Scalable Python project structure for bundles | `databricks.yml`, `resources/`, `src/`, `pyproject.toml` |
| §1 Dependency troubleshooting (PyPI / wheel / sdist) | `resources/*.yml` environments, `docs/DEPENDENCIES.md` |
| §1 Testing: assertDataFrameEqual, assertSchemaEqual, DataFrame.transform | `src/retail_etl/transforms.py`, `tests/` |
| §4 REST API / CLI / SDK monitoring | `monitoring/` |
| §8 Deploy with bundles, job repair + parameter overrides | Steps 4–6 below |
| §8 Git-based CI/CD with Git folders | `.github/workflows/ci-cd.yml`, Step 7 |

```
retail_lab/
├── databricks.yml              # bundle root: artifacts, variables, targets (dev/staging/prod)
├── resources/
│   ├── retail_job.yml          # serverless multi-task job (notebook → wheel → pipeline → test)
│   └── retail_pipeline.yml     # Lakeflow Declarative Pipeline (serverless)
├── src/
│   ├── retail_etl/             # installable package → built into a wheel
│   │   ├── transforms.py       # pure DataFrame→DataFrame functions (.transform-friendly)
│   │   ├── schemas.py          # expected schemas (contracts)
│   │   └── main.py             # wheel entry point
│   └── retail_pipeline/transformations/orders.py   # pipeline reuses the same transforms
├── notebooks/00_setup_sample_data.py
├── tests/unit/                 # local pytest, no workspace needed
├── tests/integration/          # runs as the last job task against real tables
├── monitoring/                 # SDK, CLI, REST and system-table versions of the same checks
├── docs/DEPENDENCIES.md        # troubleshooting matrix + practice drills
└── .github/workflows/ci-cd.yml
```

---

## Step 0: Prerequisites (laptop)
- Python 3.10+ and **Java 17** (needed only for local PySpark tests)
- Databricks CLI ≥ 0.270: `brew install databricks/tap/databricks`, or on Windows `winget install Databricks.DatabricksCLI`, or use the curl install script in the docs
- `jq` (for `monitor_cli.sh`)
- Git + a GitHub account

```bash
cd retail_lab
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Step 1: Run the unit tests locally
```bash
pytest -v
```
Expect 10 passed. Read `tests/unit/test_transforms.py` closely. It shows:
- `assertDataFrameEqual(actual, expected)`: row order ignored by default, `checkRowOrder=True` to enforce it, `rtol`/`atol` for floats, and `expected` given as a list of `Row`s
- `assertSchemaEqual(actual.schema, expected_schema)`, plus `ignoreNullable=True` in the integration test
- `df.transform(fn)`, `df.transform(fn, arg)` (Spark 3.3+), and the closure style `df.transform(make_fn(arg))`

> Exam tip: keep transforms pure, with no reads, writes, or `spark.table()` inside them. Then they test with tiny in-memory DataFrames, and the job and the pipeline share them.

## Step 2: Authenticate the CLI to your workspace
```bash
databricks auth login --host https://<your-workspace>.cloud.databricks.com
# accept the profile name it suggests, e.g. DEFAULT
databricks current-user me          # sanity check
```
Your host is the URL in the browser when you're in your workspace (the part before `/?o=` or `/browse`).

## Step 3: Validate the bundle
```bash
databricks bundle validate          # target "dev" is the default
databricks bundle validate -t prod  # shows production-mode checks
```
Validate resolves variables, includes and paths without deploying anything. Errors about paths usually mean a relative path is wrong *relative to the YAML file it's in*. For example, `../dist/*.whl` is written from inside `resources/`.

## Step 4: Deploy to dev
```bash
databricks bundle deploy
databricks bundle summary           # shows the deployed job/pipeline IDs + URLs
```
What happened:
1. The `artifacts` block ran `python -m build --wheel` and put the wheel in `dist/`.
2. Files were synced to `/Workspace/Users/<you>/.bundle/retail_lab/dev/`.
3. A job `[dev <you>] retail_etl_job` and a pipeline `[dev <you>] retail_pipeline` were created. Development mode added the prefix and paused the schedule.

Check it in the UI: **Jobs & Pipelines**.

## Step 5: Run it
```bash
databricks bundle run retail_job
```
The tasks run in this order: `setup_sample_data` (notebook) → `etl` (wheel) → `refresh_pipeline` → `integration_test`.
Then check the tables in **Catalog → workspace → retail_dev**.

## Step 6: Break it, debug it, repair it (§8 + §4)
```bash
# 1. Force a failure with a parameter override. No redeploy is needed.
databricks bundle run retail_job --params fail=true

# 2. Investigate three ways
bash monitoring/monitor_cli.sh
python monitoring/monitor_sdk.py --job-name retail_etl_job --pipeline-name retail_pipeline
#    + the REST version: monitoring/monitor_rest.sh  (needs DATABRICKS_TOKEN)

# 3. Repair: re-run ONLY the failed task + its downstream tasks, with fail=false
python monitoring/monitor_sdk.py --job-name retail_etl_job --repair
#    CLI equivalent:
#    databricks jobs repair-run <RUN_ID> --rerun-all-failed-tasks --json '{"job_parameters":{"fail":"false"}}'
```
In the UI, open the failed run and click **Repair run**. The successful `setup_sample_data` task is not re-run. That's the point of a repair: it reuses the original run ID and skips the work that already succeeded.

Also try `monitoring/system_tables.sql` in the SQL Editor.

## Step 7: GitHub + Git folders + CI/CD (§8)
1. **Create the GitHub repo** (empty, no README) named `retail_lab`, then:
   ```bash
   git init && git add . && git commit -m "Initial bundle"
   git branch -M main
   git remote add origin https://github.com/<you>/retail_lab.git
   git push -u origin main
   ```
2. **Link GitHub to Databricks**: avatar → **Settings → Linked accounts → Git integration → GitHub** (use the Databricks GitHub App, or a PAT).
3. **Create a Git folder (dev)**: **Workspace → Users → you → Create → Git folder**, paste the repo URL. This is your feature-branch workspace. Create a branch, edit, commit and push from the Git dialog.
4. **Create the prod Git folder** that CI keeps on `main`:
   ```bash
   databricks repos create https://github.com/<you>/retail_lab gitHub --path /Workspace/Shared/retail_lab_prod
   ```
5. **Create a token** for CI: **Settings → Developer → Access tokens → Generate**.
6. **Add GitHub secrets**: repo → Settings → Secrets and variables → Actions → `DATABRICKS_HOST`, `DATABRICKS_TOKEN`.
7. Optional: GitHub → Settings → Environments → `production` → required reviewers. This adds a manual approval gate.
8. **Try the flow**: create a branch, change something in `transforms.py` and its test, open a PR. CI runs the tests + validate. Merge it, and CI deploys to staging, runs the integration test, deploys prod, and moves the prod Git folder to the latest `main`.

> Exam framing: **bundles** deploy *resources* (jobs, pipelines…) plus code, for every environment. **Git folders** are for interactive development, and for keeping a workspace copy of the code in sync with a branch (`repos update`). Use Git folders for the source code and bundles for deployment. Don't build CI on manual pulls in the UI.

## Step 8: Dependency drills (§1)
Work through the drills at the bottom of `docs/DEPENDENCIES.md`. Each one breaks the install in a different way (version conflict, missing environment_key, stale wheel version, source archive).

## Clean up
```bash
databricks bundle destroy            # dev
databricks bundle destroy -t staging
databricks bundle destroy -t prod
```

## Free Edition notes
- Serverless only. Classic `job_clusters`/`libraries` are left as comments in `retail_job.yml` for exam reference.
- The catalog is `workspace`. Change `variables.catalog` if your workspace uses another catalog.
- Service principals for `run_as` aren't assumed here. Prod runs as you, and production mode warns about this. In a real workspace, use a service principal.
- Some `system.lakeflow.*` tables may not be populated on Free Edition.
