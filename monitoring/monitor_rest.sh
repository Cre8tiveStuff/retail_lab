#!/usr/bin/env bash
# The same monitoring with raw REST API calls (what the CLI and SDK wrap).
# export DATABRICKS_HOST=https://<your-workspace>.cloud.databricks.com
# export DATABRICKS_TOKEN=<personal access token>  (Settings > Developer > Access tokens)
# export JOB_ID=... PIPELINE_ID=... RUN_ID=...
set -euo pipefail
H="Authorization: Bearer $DATABRICKS_TOKEN"

# List runs of a job (Jobs API 2.2)
curl -s -H "$H" "$DATABRICKS_HOST/api/2.2/jobs/runs/list?job_id=$JOB_ID&limit=5&expand_tasks=true" | jq '.runs[] | {run_id, state}'

# One run, with its tasks
curl -s -H "$H" "$DATABRICKS_HOST/api/2.2/jobs/runs/get?run_id=$RUN_ID" | jq '.tasks[] | {task_key, run_id, state}'

# Output / error of a TASK run
# curl -s -H "$H" "$DATABRICKS_HOST/api/2.2/jobs/runs/get-output?run_id=<task_run_id>" | jq '{error, error_trace}'

# Repair a run with a parameter override
# curl -s -X POST -H "$H" "$DATABRICKS_HOST/api/2.2/jobs/runs/repair" \
#   -d "{\"run_id\": $RUN_ID, \"rerun_all_failed_tasks\": true, \"job_parameters\": {\"fail\": \"false\"}}"

# Pipeline status, updates, and event log
curl -s -H "$H" "$DATABRICKS_HOST/api/2.0/pipelines/$PIPELINE_ID" | jq '{state, health, latest_updates}'
curl -s -H "$H" "$DATABRICKS_HOST/api/2.0/pipelines/$PIPELINE_ID/updates?max_results=5" | jq '.updates'
curl -s -G -H "$H" "$DATABRICKS_HOST/api/2.0/pipelines/$PIPELINE_ID/events" \
  --data-urlencode "filter=level='ERROR'" --data-urlencode "max_results=10" | jq '.events[] | {timestamp, event_type, message}'
