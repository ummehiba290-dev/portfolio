"""Central, bounded recovery and per-run agent health accounting.

Recovery is deliberately limited to transient infrastructure errors and safe data
normalisation. It never changes outreach eligibility, consent, MX, suppression,
country, or send-cap decisions.
"""
import time
import urllib.error
from typing import Callable, Any


TRANSIENT_ERRORS = (TimeoutError, ConnectionError, OSError, urllib.error.URLError)


def retry_transient(operation: Callable[[], Any], *, label: str = "operation",
                    attempts: int = 3, delays=(0.25, 0.5), events=None,
                    sleep: Callable[[float], None] = time.sleep):
    """Retry only clearly transient transport failures; never retry arbitrary errors."""
    attempts = max(1, min(int(attempts), 3))
    events = events if events is not None else []
    for attempt in range(1, attempts + 1):
        try:
            return operation()
        except TRANSIENT_ERRORS as exc:
            if attempt >= attempts:
                events.append(f"{label}: transient recovery exhausted after {attempt} attempt(s) ({type(exc).__name__}).")
                raise
            delay = delays[min(attempt - 1, len(delays) - 1)] if delays else 0
            events.append(f"{label}: transient {type(exc).__name__}; retry {attempt + 1}/{attempts}.")
            if delay:
                sleep(delay)


def sanitize_pending_queue(items):
    """Normalize and deduplicate exact email/domain duplicates without dropping valid leads.

    All distinct records, including held, pending, ready, and archived records, remain.
    When duplicate records exist, non-empty evidence/status fields are merged into the
    first record. Suppression and qualification are intentionally not evaluated here.
    """
    result = []
    positions = {}
    malformed = duplicates = 0
    for raw in items or []:
        if not isinstance(raw, dict):
            malformed += 1
            continue
        lead = dict(raw)
        email = str(lead.get("email", "") or "").strip().lower()
        domain = str(lead.get("domain", "") or "").strip().lower().removeprefix("www.")
        if email:
            lead["email"] = email
        if domain:
            lead["domain"] = domain
        key = (email, domain)
        if not email or not domain:
            result.append(lead)
            continue
        if key not in positions:
            positions[key] = len(result)
            result.append(lead)
            continue
        duplicates += 1
        existing = result[positions[key]]
        for field, value in lead.items():
            if (field not in existing or existing[field] in (None, "", [], {})) and value not in (None, "", [], {}):
                existing[field] = value
    return result, {"malformed": malformed, "duplicates_merged": duplicates, "retained": len(result)}


def alert_degraded_agents(snapshot, notifier, events=None):
    """Escalate one aggregated alert when an agent remains degraded at cycle end.

    The notification contains agent names/states only; it never includes prospect data.
    A failed alert is recorded but does not crash the sales cycle or relax any gate.
    """
    events = events if events is not None else []
    states = snapshot if isinstance(snapshot, dict) else {}
    degraded = {
        str(name): str(value.get("state", "UNKNOWN")).upper()
        for name, value in states.items()
        if isinstance(value, dict)
        and str(value.get("state", "")).upper() in {"DEGRADED", "FAILED", "BLOCKED"}
    }
    if not degraded:
        return {"degraded_agents": {}, "alert_delivered": None}
    summary = "; ".join(f"{name}={state}" for name, state in sorted(degraded.items()))
    try:
        delivered = bool(notifier(
            "Agent health",
            RuntimeError(summary),
            recommended_action=(
                "Inspect the linked run. Retry transient infrastructure failures; "
                "repair provider/configuration errors. Keep compliance, suppression, "
                "MX and send limits unchanged."
            ),
        ))
    except Exception as exc:
        delivered = False
        events.append(f"Guardian RED ALERT delivery raised {type(exc).__name__}; workflow continues with gates intact.")
    events.append(
        f"Guardian RED ALERT {'delivered' if delivered else 'not delivered'} for degraded agent(s): {summary}."
    )
    return {"degraded_agents": degraded, "alert_delivered": delivered}


class AgentRecoveryController:
    """Tracks Hunter, Strategist, Closer and Supervisor health for one run."""
    AGENTS = ("Hunter", "Strategist", "Closer", "Supervisor")

    def __init__(self, events=None):
        self.events = events if events is not None else []
        self.status = {name: {"state": "NOT_STARTED", "checks": 0, "failures": 0} for name in self.AGENTS}

    def observe(self, agent: str, state: str, detail: str = ""):
        if agent not in self.status:
            return
        entry = self.status[agent]
        entry["state"] = str(state).upper()
        entry["checks"] += 1
        if entry["state"] in {"DEGRADED", "FAILED", "BLOCKED"}:
            entry["failures"] += 1
        suffix = f" — {detail}" if detail else ""
        self.events.append(f"{agent} health: {entry['state']}{suffix}")

    def complete_if_started(self, agent: str, detail: str = "cycle completed") -> bool:
        """Mark an idle-but-successfully-completed agent healthy without masking failures."""
        entry = self.status.get(agent)
        if not entry or entry["state"] != "STARTED":
            return False
        self.observe(agent, "HEALTHY", detail)
        return True

    def snapshot(self):
        return {name: dict(value) for name, value in self.status.items()}

    def summary(self):
        return " | ".join(
            f"{name}={item['state']} ({item['checks']} checks, {item['failures']} degraded)"
            for name, item in self.status.items()
        )
