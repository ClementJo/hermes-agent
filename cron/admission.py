"""Profile-scoped admission of a claimed cron execution, before script or agent startup."""
from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)


def configured_provider():
    from hermes_cli.config import load_config_readonly
    from hermes_cli.managed_scope import load_managed_config

    managed = load_managed_config(strict=True)
    policy = managed.get("cron", {})
    if "admission_plugin" not in policy:
        policy = load_config_readonly().get("cron", {})
    return policy.get("admission_plugin")


def decision(job, execution_id):
    """Return (terminal status, reason), or None for an admitted execution."""
    try:
        provider = configured_provider()
        if provider is None:
            return None
        from cron.execution_identity import current_cron_execution
        from hermes_cli.plugins import _ensure_plugins_discovered

        identity = current_cron_execution()
        if identity is None or (identity.job_id, identity.execution_id) != (job["id"], execution_id):
            return "refused", "identity_unavailable"
        from cron.executions import execution_owner_live, get_execution
        from cron.cancellation import CancelRequest
        record = get_execution(execution_id)
        if not record or record["job_id"] != identity.job_id or record["status"] != "running" or not execution_owner_live(execution_id, identity.job_id):
            return "refused", "identity_unavailable"
        if CancelRequest(execution_id).is_set():
            return "refused", "job_cancelled"
        manager = _ensure_plugins_discovered()
        with manager._discovery_lock:
            callback = manager._cron_admission_providers[provider]
        answer = callback(execution=identity, job=job.copy())
        if answer == {"decision": "allow"}:
            return ("refused", "job_cancelled") if CancelRequest(execution_id).is_set() else None
        if isinstance(answer, dict) and answer.get("decision") in {"refused", "deferred"}:
            reason = answer.get("reason")
            if isinstance(reason, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", reason):
                return answer["decision"], reason
    except (Exception, SystemExit) as exc:
        logger.warning("Cron admission unavailable (%s)", type(exc).__name__)
    return "refused", "admission_unavailable"


def settle(job, execution_id, verdict, fire_owner, *, recovered=False):
    """Advance the occurrence and close its native attempt without producing or delivering output."""
    from cron.executions import finish_execution, recover_receipted_execution
    from cron.jobs import mark_job_run
    from cron.scheduler_authority import journal_path

    status, reason = verdict
    mark_job_run(job["id"], False, reason, status=status, expected_fire_owner=fire_owner,
                 execution_id=execution_id)
    if recovered:
        closed = recover_receipted_execution(execution_id, job["id"], success=False,
                                             error=reason, admission_status=status)
    else:
        closed = finish_execution(execution_id, success=False, error=reason, admission_status=status)
    if closed:
        journal_path(job["id"], execution_id).unlink(missing_ok=True)
    return bool(closed)
