"""Privacy-conscious Gemini Interactions API gateway with bounded transient-error recovery.

API keys are read only from the environment and are never logged or stored.
"""
import json
import os
import time
import urllib.error
import urllib.request
from typing import Optional


API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
TRANSIENT_HTTP_ERRORS = {500, 502, 503, 504}
RETRY_DELAYS_SECONDS = (1, 2)


def _extract_text(data: dict) -> Optional[str]:
    output = data.get("output_text")
    if isinstance(output, str) and output.strip():
        return output.strip()

    chunks = []
    for step in data.get("steps", []):
        if not isinstance(step, dict) or step.get("type") != "model_output":
            continue
        for part in step.get("content", []):
            if isinstance(part, dict) and part.get("type") == "text":
                value = part.get("text")
                if isinstance(value, str):
                    chunks.append(value)
    result = "".join(chunks).strip()
    return result or None


def _request_model(api_key: str, model: str, prompt: str, timeout: int) -> Optional[str]:
    payload = {
        "model": model,
        "input": prompt[:24000],
        "store": False,
    }
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
            "User-Agent": "Ummehiba-Agency-AI/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    return _extract_text(data)


def generate_text(prompt: str, timeout: int = 30) -> Optional[str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or not isinstance(prompt, str) or not prompt.strip():
        return None

    primary = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    configured_fallbacks = os.getenv("GEMINI_FALLBACK_MODELS", "").strip()
    legacy_fallback = os.getenv("GEMINI_FALLBACK_MODEL", "").strip()
    if configured_fallbacks:
        fallbacks = [item.strip() for item in configured_fallbacks.split(",") if item.strip()]
        if legacy_fallback:
            fallbacks.insert(0, legacy_fallback)
    else:
        fallbacks = [legacy_fallback or "gemini-3.8-flash", "gemini-4-hydrogen"]
    models = []
    for model in [primary] + fallbacks:
        if model and model not in models:
            models.append(model)

    for model_index, model in enumerate(models):
        for attempt in range(len(RETRY_DELAYS_SECONDS) + 1):
            try:
                result = _request_model(api_key, model, prompt, timeout)
                if result:
                    if model_index:
                        print("[AI GATEWAY] Backup Gemini model returned a response.")
                    return result
                print("[AI GATEWAY] Gemini returned no usable text; using safe non-AI fallback.")
                return None
            except urllib.error.HTTPError as exc:
                status = exc.code
                if status in TRANSIENT_HTTP_ERRORS and attempt < len(RETRY_DELAYS_SECONDS):
                    delay = RETRY_DELAYS_SECONDS[attempt]
                    print(f"[AI GATEWAY] Temporary HTTP {status}; retry {attempt + 1} in {delay}s.")
                    time.sleep(delay)
                    continue
                if (status in TRANSIENT_HTTP_ERRORS or status in (404, 429)) and model_index + 1 < len(models):
                    print(f"[AI GATEWAY] Primary model unavailable (HTTP {status}); trying configured backup model once.")
                    break
                print(f"[AI GATEWAY ERROR] Gemini API returned HTTP {status}; no unsafe fallback will be sent.")
                return None
            except (TimeoutError, urllib.error.URLError, OSError) as exc:
                if attempt < len(RETRY_DELAYS_SECONDS):
                    delay = RETRY_DELAYS_SECONDS[attempt]
                    print(f"[AI GATEWAY] Temporary network error ({type(exc).__name__}); retry {attempt + 1} in {delay}s.")
                    time.sleep(delay)
                    continue
                if model_index + 1 < len(models):
                    print("[AI GATEWAY] Primary model network failure; trying configured backup model.")
                    break
                print(f"[AI GATEWAY ERROR] Gemini request failed ({type(exc).__name__}); using safe non-AI fallback.")
                return None
            except (ValueError, TypeError) as exc:
                print(f"[AI GATEWAY ERROR] Gemini response could not be parsed ({type(exc).__name__}).")
                return None
    return None
