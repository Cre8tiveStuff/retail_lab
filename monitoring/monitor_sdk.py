"""Section 4: monitor and analyze jobs and pipelines with the Databricks Python SDK.

    pip install databricks-sdk
    python monitoring/monitor_sdk.py --job-name retail_etl_job --pipeline-name retail_pipeline
    python monitoring/monitor_sdk.py --job-name retail_etl_job --repair   # repair latest failed run, fail=false

Auth uses the same config as the CLI: ~/.databrickscfg profile, or the env vars DATABRICKS_HOST + DATABRICKS_TOKEN.
"""
import argparse
from datetime import datetime, timezone

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.jobs import RunResultState


def ts(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S") if ms else "-"


def find_job_id(w, name):
    # In dev mode the job is named "[dev you] retail_etl_job", so match on substring.
    for j in w.jobs.list():
        if j.settings and name in (j.settings.name or ""):
            return j.job_id, j.settings.name
    raise SystemExit(f"No job containing '{name}'")


def find_pipeline_id(w, name):
    for p in w.pipelines.list_pipelines(filter=f"name LIKE '%{name}%'"):
        return p.pipeline_id, p.name
    raise SystemExit(f"No pipeline containing '{name}'")


def job_report(w, job_id, limit=10):
    runs = list(w.jobs.list_runs(job_id=job_id, limit=limit, expand_tasks=True))
    ok = sum(1 for r in runs if r.state and r.state.result_state == RunResultState.SUCCESS)
    print(f"Success rate (last {len(runs)}): {ok}/{len(runs)}")
    for r in runs:
        s = r.state
        print(f"run {r.run_id}  {ts(r.start_time)}  "
              f"{s.life_cycle_state.value if s and s.life_cycle_state else '-'}/"
              f"{s.result_state.value if s and s.result_state else '-'}  {(r.run_duration or 0)/1000:.0f}s")
        for t in r.tasks or []:
            res = t.state.result_state.value if t.state and t.state.result_state else "-"
            print(f"    {t.task_key:<20} {res:<12} {(t.execution_duration or 0)/1000:.0f}s")
            if res == "FAILED":
                # get_run_output takes the TASK run_id, not the parent job run_id
                out = w.jobs.get_run_output(t.run_id)
                print(f"      error: {out.error}")
    return runs


def repair_latest_failure(w, runs):
    failed = [r for r in runs if r.state and r.state.result_state == RunResultState.FAILED]
    if not failed:
        print("No failed run to repair.")
        return
    run = failed[0]
    print(f"Repairing run {run.run_id} (failed tasks + downstream) with fail=false ...")
    result = w.jobs.repair_run(
        run_id=run.run_id,
        rerun_all_failed_tasks=True,
        job_parameters={"fail": "false"},   # parameter override on repair
    ).result()                                # waits for completion
    print("Repair finished:", result.state.result_state)


def pipeline_report(w, pipeline_id):
    p = w.pipelines.get(pipeline_id)
    print(f"State: {p.state}   Health: {p.health}")
    for u in (w.pipelines.list_updates(pipeline_id, max_results=5).updates or []):
        print(f"  update {u.update_id}  {u.state}  {ts(u.creation_time)}  full_refresh={u.full_refresh}")
    print("  Recent ERROR/WARN events:")
    n = 0
    for e in w.pipelines.list_pipeline_events(pipeline_id, filter="level in ('ERROR','WARN')"):
        print(f"   [{e.level}] {e.timestamp} {e.event_type}: {(e.message or '')[:160]}")
        n += 1
        if n == 10:
            break
    print("   none" if n == 0 else "")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--job-name", required=True)
    ap.add_argument("--pipeline-name")
    ap.add_argument("--profile")
    ap.add_argument("--repair", action="store_true")
    a = ap.parse_args()

    w = WorkspaceClient(profile=a.profile)
    print("Connected as", w.current_user.me().user_name)
    job_id, jname = find_job_id(w, a.job_name)
    print(f"\n=== Job: {jname} ({job_id}) ===")
    runs = job_report(w, job_id)
    if a.repair:
        repair_latest_failure(w, runs)
    if a.pipeline_name:
        pid, pname = find_pipeline_id(w, a.pipeline_name)
        print(f"\n=== Pipeline: {pname} ({pid}) ===")
        pipeline_report(w, pid)
