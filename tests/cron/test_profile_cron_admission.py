"""A required profile admission decision precedes the script-only executor."""
import pytest


@pytest.mark.parametrize("source", ["builtin", "direct"])
def test_admission_precedes_run_job(monkeypatch, tmp_path, source):
    from cron import admission, executions, jobs, scheduler

    monkeypatch.setattr(executions, "EXECUTIONS_FILE", tmp_path / "cron" / "executions.db")
    calls = []
    job = {"id": "012345abcdef", "no_agent": True, "script": "witness.py"}
    attempt = executions.create_execution(job["id"], source=source)
    job["execution_id"] = attempt["id"]
    monkeypatch.setattr(scheduler, "claim_dispatch", lambda _: True)
    monkeypatch.setattr(scheduler, "mark_job_run", lambda *args, **kwargs: True)
    monkeypatch.setattr(jobs, "mark_job_run", lambda *args, **kwargs: True)
    monkeypatch.setattr(admission, "decision", lambda job, execution_id: ("deferred", "approval_pending"))
    def witness(*args, **kwargs):
        calls.append("executor")
        return True, "", "", None
    monkeypatch.setattr(scheduler, "run_job", witness)
    scheduler._run_one_job_body(job)
    assert not calls
    record = executions.get_execution(attempt["id"])
    assert (record["status"], record["error"]) == ("deferred", "approval_pending")


def test_admission_uses_live_profile_provider(monkeypatch, tmp_path):
    from threading import RLock
    from types import SimpleNamespace
    from cron import admission, executions
    from cron.execution_identity import enter_cron_execution, exit_cron_execution
    from hermes_cli import plugins

    monkeypatch.setattr(executions, "EXECUTIONS_FILE", tmp_path / "cron" / "executions.db")
    monkeypatch.setattr(admission, "configured_provider", lambda: "governor")
    providers = {}
    manager = SimpleNamespace(_discovery_lock=RLock(), _cron_admission_providers=providers)
    monkeypatch.setattr(plugins, "_ensure_plugins_discovered", lambda: manager)
    job = {"id": "012345abcdef"}
    attempt = executions.create_execution(job["id"], source="direct")["id"]
    record = executions.mark_execution_running(attempt)
    assert admission.decision(job, attempt) == ("refused", "identity_unavailable")
    token = enter_cron_execution(job, attempt, record)
    try:
        assert admission.decision(job, attempt) == ("refused", "admission_unavailable")
        providers["governor"] = lambda **_: {"decision": "deferred", "reason": "approval_pending"}
        assert admission.decision(job, attempt) == ("deferred", "approval_pending")
        providers["governor"] = lambda **_: {"decision": "allow"}
        assert admission.decision(job, attempt) is None
        assert admission.decision(dict(id="fedcba543210"), attempt) == ("refused", "identity_unavailable")
    finally:
        exit_cron_execution(token)


def test_retry_receipt_and_manual_queue_are_atomic(monkeypatch, tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from cron import jobs, executions

    monkeypatch.setattr(executions, "EXECUTIONS_FILE", tmp_path / "cron" / "executions.db")
    with jobs.use_cron_store(tmp_path):
        job = jobs.create_job("A local reminder", "every 15m")
        attempt = executions.create_execution(job["id"], source="builtin")["id"]
        executions.finish_execution(attempt, success=False, error="approval_pending", admission_status="deferred")

    def retry(_):
        with jobs.use_cron_store(tmp_path):
            return jobs.retry_unstarted_job(job["id"], attempt)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(retry, range(2)))
    assert results[0]["manual_run_at"] == results[1]["manual_run_at"]
    assert results[0]["admission_retries"] == [attempt]
