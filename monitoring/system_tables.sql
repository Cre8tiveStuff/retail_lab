-- Analyze job runs and pipeline data quality with system tables (run in the SQL Editor).
-- Lakeflow system tables can lag by up to a few hours, and availability depends on workspace settings.

-- Job run outcomes, last 7 days
SELECT j.name, t.run_id, t.result_state, t.period_start_time, t.period_end_time,
       timestampdiff(SECOND, t.period_start_time, t.period_end_time) AS seconds
FROM system.lakeflow.job_run_timeline t
JOIN system.lakeflow.jobs j USING (workspace_id, job_id)
WHERE j.name LIKE '%retail_etl_job%' AND t.period_start_time > current_timestamp() - INTERVAL 7 DAYS
ORDER BY t.period_start_time DESC;

-- Which task fails most
SELECT task_key, result_state, count(*) AS n
FROM system.lakeflow.job_task_run_timeline
WHERE period_start_time > current_timestamp() - INTERVAL 7 DAYS
GROUP BY ALL ORDER BY n DESC;

-- Pipeline event log (replace with your schema): data-quality expectation results
SELECT timestamp, details:flow_progress:data_quality:expectations
FROM event_log(TABLE(workspace.retail_dev.orders_silver_p))
WHERE event_type = 'flow_progress' AND details:flow_progress:data_quality IS NOT NULL
ORDER BY timestamp DESC;
