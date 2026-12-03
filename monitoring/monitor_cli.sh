#!/usr/bin/env bash
# Section 4: the same monitoring with the Databricks CLI.
# Usage: bash monitoring/monitor_cli.sh            (needs jq)
set -euo pipefail

# Look up IDs from the bundle itself. No copy-pasting.
JOB_ID=$(databricks bundle summary -o json | jq -r '.resources.jobs.retail_job.id')
PIPELINE_ID=$(databricks bundle summary -o json | jq -r '.resources.pipelines.retail_pipeline.id')
echo "job=$JOB_ID pipeline=$PIPELINE_ID"

echo "--- last 5 runs ---"
databricks jobs list-runs --job-id "$JOB_ID" --limit 5 -o json \
  | jq -r '.[] | "\(.run_id)  \(.state.life_cycle_state)/\(.state.result_state // "-")  \(.run_duration // 0 | ./1000)s"'

LAST_RUN=$(databricks jobs list-runs --job-id "$JOB_ID" --limit 1 -o json | jq -r '.[0].run_id')

echo "--- tasks of run $LAST_RUN ---"
databricks jobs get-run "$LAST_RUN" -o json \
  | jq -r '.tasks[] | "\(.task_key)  run_id=\(.run_id)  \(.state.result_state // .state.life_cycle_state)"'

echo "--- error output of failed tasks ---"
for TASK_RUN in $(databricks jobs get-run "$LAST_RUN" -o json | jq -r '.tasks[] | select(.state.result_state=="FAILED") | .run_id'); do
  databricks jobs get-run-output "$TASK_RUN" -o json | jq -r '.error, .error_trace' | head -20
done

echo "--- pipeline updates + error events ---"
databricks pipelines list-updates "$PIPELINE_ID" -o json | jq -r '.updates[:5][] | "\(.update_id)  \(.state)"'
databricks pipelines list-pipeline-events "$PIPELINE_ID" --filter "level='ERROR'" --max-results 10 -o json \
  | jq -r '.[] | "\(.timestamp)  \(.event_type)  \(.message)"' || true

# Repair a failed run: rerun only failed tasks and override a job parameter.
#   databricks jobs repair-run "$LAST_RUN" --rerun-all-failed-tasks --json '{"job_parameters":{"fail":"false"}}'
# Run with overrides (no redeploy needed):
#   databricks bundle run retail_job --params fail=true
#   databricks jobs run-now "$JOB_ID" --json '{"job_parameters":{"fail":"true"}}'
