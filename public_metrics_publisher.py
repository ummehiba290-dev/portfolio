"""Build a strictly aggregate, zero-PII public operations metrics document."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path


def build_public_metrics(source, *, previous_total_runs=0, run_status="success", now=None):
    source = source if isinstance(source, dict) else {}
    previous_total_runs = max(0, int(previous_total_runs or 0))
    def number(*keys):
        for key in keys:
            value = source.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                return int(value)
        return 0
    timestamp = now or datetime.now(timezone.utc)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    operational = str(run_status).lower() in {"success", "completed", "operational"}
    run_number = os.getenv("GITHUB_RUN_NUMBER", "")
    run_floor = int(run_number) if str(run_number).isdigit() else 0
    dispatches = number("total_mails_sent", "smtp_accepted_sends", "lifetime_dispatches_count")
    capacity = number("email_ramp_daily_limit", "daily_email_cap") or 24
    return {
        "total_runs_completed": max(previous_total_runs + 1, run_floor),
        "lifetime_dispatches_count": dispatches,
        "system_health_status": "OPERATIONAL" if operational else "DEGRADED",
        "engine_ramp_capacity": f"{capacity}/day",
        "last_cycle_timestamp": timestamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        # No uptime monitor/SLI is wired into this workflow. Do not publish the
        # requested 99.9% as verified availability without measured evidence.
        "verified_service_availability": "NOT_MEASURED",
        "service_availability_target": "99.9%",
        "leads_discovered": number("total_leads_analyzed", "leads_discovered"),
        "mx_validated_contacts": number("mx_valid_count", "mx_validated_contacts"),
        "smtp_accepted_sends": dispatches,
        "qualified_replies": number("qualified_replies"),
        "deals_accepted_awaiting_payment": number("deals_locked", "deals_accepted_awaiting_payment"),
        "payment_action_required": number("payment_action_required"),
        "metric_scope": "latest_completed_cycle",
        "source": "GitHub Actions aggregate workflow telemetry",
        "source_run_number": os.getenv("GITHUB_RUN_NUMBER", ""),
    }


def write_public_metrics(path="public_metrics.json", *, previous_total_runs=None, run_status=None):
    path = Path(path)
    source = {}
    if path.exists():
        try:
            source = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            source = {}
    if previous_total_runs is None:
        previous_total_runs = source.get("total_runs_completed", 0)
    payload = build_public_metrics(
        source,
        previous_total_runs=previous_total_runs,
        run_status=run_status or os.getenv("CYCLE_STATUS", "success"),
    )
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    previous = os.getenv("PREVIOUS_TOTAL_RUNS")
    write_public_metrics(
        previous_total_runs=int(previous) if previous and previous.isdigit() else None,
        run_status=os.getenv("CYCLE_STATUS", "success"),
    )
