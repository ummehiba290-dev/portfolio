"""Repository-local bounded recovery and Discord escalation helper."""
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

RETRYABLE_HTTP = {429, 500, 502, 503, 504}


def redact(value):
    value = str(value or "")
    value = re.sub(r"(?i)(api[_-]?key|token|password|secret|authorization)\s*[:=]\s*[^\s,;]+", r"\1=[REDACTED]", value)
    value = re.sub(r"(?i)Bearer\s+[A-Za-z0-9._~+/-]+=*", "Bearer [REDACTED]", value)
    value = re.sub(r"https?://[^/@\s]+:[^/@\s]+@", "https://[REDACTED]@", value)
    return value[:900]


def retry_operation(operation, *, component="unknown", attempts=4, base_delay=1.0, max_delay=12.0,
                    sleep=time.sleep, jitter=random.uniform):
    """Retry only transient HTTP/network errors; never wrap non-idempotent sends."""
    attempts = max(1, min(int(attempts), 5))
    for attempt in range(1, attempts + 1):
        try:
            return operation()
        except urllib.error.HTTPError as exc:
            retryable = exc.code in RETRYABLE_HTTP
            if not retryable or attempt == attempts:
                raise
            delay = min(max_delay, base_delay * (2 ** (attempt - 1))) + jitter(0, 0.25)
            print(f"[GUARDIAN] {component}: HTTP {exc.code}; retry {attempt + 1}/{attempts}.")
            sleep(delay)
        except (TimeoutError, ConnectionError, OSError, urllib.error.URLError) as exc:
            if attempt == attempts:
                raise
            delay = min(max_delay, base_delay * (2 ** (attempt - 1))) + jitter(0, 0.25)
            print(f"[GUARDIAN] {component}: {type(exc).__name__}; retry {attempt + 1}/{attempts}.")
            sleep(delay)


def notify_red_alert(component, error, recommended_action="Inspect the failed component; do not bypass security or payment checks."):
    """Send a sanitized Discord RED ALERT. Returns False if no webhook succeeds."""
    names = ("DISCORD_BOSS_WEBHOOK", "DEAL_LOCK_WEBHOOK", "BOSS_DISCORD", "BOSS_DISCORD_WEBHOOK", "DISCORD_WEBHOOK")
    urls = list(dict.fromkeys(os.getenv(name, "").strip() for name in names if os.getenv(name, "").strip()))
    run_url = f"{os.getenv('GITHUB_SERVER_URL', 'https://github.com')}/{os.getenv('GITHUB_REPOSITORY', 'repository')}/actions/runs/{os.getenv('GITHUB_RUN_ID', 'manual')}"
    message = (
        "🚨 **RED ALERT — Self-Healing Guardian**\n"
        f"**Repository:** {redact(os.getenv('GITHUB_REPOSITORY', 'unknown'))}\n"
        f"**Component:** {redact(component)}\n"
        f"**Error:** {redact(f'{type(error).__name__}: {error}')}\n"
        f"**Recommended action:** {redact(recommended_action)}\n"
        f"**Run:** {run_url}"
    )
    payload = json.dumps({"content": message}).encode()
    delivered = False
    for url in urls:
        try:
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "Ummehiba-Guardian/1.0"}, method="POST")
            with urllib.request.urlopen(req, timeout=8) as response:
                delivered = delivered or 200 <= response.status < 300
        except Exception as exc:
            print(f"[GUARDIAN] Discord delivery failed: {type(exc).__name__}")
    if not delivered:
        print(f"[GUARDIAN RED ALERT NOT DELIVERED] {redact(component)}: {redact(error)}")
    return delivered


if __name__ == "__main__":
    component = sys.argv[1] if len(sys.argv) > 1 else "GitHub Actions workflow"
    message = os.getenv("GUARDIAN_ERROR", "Workflow failed; inspect the linked run logs.")
    notify_red_alert(component, RuntimeError(message))
