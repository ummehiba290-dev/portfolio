"""Gemini generateContent gateway with bounded retries and JSON-mode output."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

TRANSIENT_HTTP_ERRORS = {500, 502, 503, 504}
RETRY_DELAYS_SECONDS = (1, 2)


def _extract_text(data: dict) -> Optional[str]:
    for candidate in data.get("candidates", []):
        if not isinstance(candidate, dict):
            continue
        content = candidate.get("content", {})
        parts = content.get("parts", []) if isinstance(content, dict) else []
        for part in parts:
            if isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"].strip():
                return part["text"].strip()
    return None


def _request_model(api_key: str, model: str, prompt: str, timeout: int) -> Optional[str]:
    model_path = urllib.parse.quote(model, safe="-._")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_path}:generateContent"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt[:24000]}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key,
                 "User-Agent": "Ummehiba-Agency-AI/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    return _extract_text(data)


def generate_text(prompt: str, timeout: int = 30) -> Optional[str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or not isinstance(prompt, str) or not prompt.strip():
        return None
    primary = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"
    configured = os.getenv("GEMINI_FALLBACK_MODELS", "").strip()
    legacy = os.getenv("GEMINI_FALLBACK_MODEL", "").strip()
    if configured:
        fallbacks = [x.strip() for x in configured.split(",") if x.strip()]
        if legacy:
            fallbacks.insert(0, legacy)
    else:
        fallbacks = [legacy or "gemini-3.8-flash", "gemini-3.5-flash-lite"]
    models = list(dict.fromkeys(x for x in [primary] + fallbacks if x))

    for model_index, model in enumerate(models):
        for attempt in range(len(RETRY_DELAYS_SECONDS) + 1):
            try:
                result = _request_model(api_key, model, prompt, timeout)
                if result:
                    if model_index:
                        print("[AI GATEWAY] Backup Gemini model returned a response.")
                    return result
                print("[AI GATEWAY] Gemini returned no usable text; static project fallback will be used.")
                return None
            except urllib.error.HTTPError as exc:
                status = exc.code
                if status in TRANSIENT_HTTP_ERRORS and attempt < len(RETRY_DELAYS_SECONDS):
                    delay = RETRY_DELAYS_SECONDS[attempt]
                    print(f"[AI GATEWAY] Temporary HTTP {status}; retry {attempt + 1} in {delay}s.")
                    time.sleep(delay)
                    continue
                if (status in TRANSIENT_HTTP_ERRORS or status in (404, 429)) and model_index + 1 < len(models):
                    print(f"[AI GATEWAY] Gemini model unavailable (HTTP {status}); trying backup.")
                    break
                print(f"[AI GATEWAY ERROR] Gemini API returned HTTP {status}; static project fallback will be used.")
                return None
            except (TimeoutError, urllib.error.URLError, OSError) as exc:
                if attempt < len(RETRY_DELAYS_SECONDS):
                    delay = RETRY_DELAYS_SECONDS[attempt]
                    print(f"[AI GATEWAY] Temporary network error ({type(exc).__name__}); retry {attempt + 1} in {delay}s.")
                    time.sleep(delay)
                    continue
                if model_index + 1 < len(models):
                    print("[AI GATEWAY] Primary Gemini network failure; trying backup.")
                    break
                print(f"[AI GATEWAY ERROR] Gemini request failed ({type(exc).__name__}); static project fallback will be used.")
                return None
            except (ValueError, TypeError) as exc:
                print(f"[AI GATEWAY ERROR] Gemini response parse failed ({type(exc).__name__}); static project fallback will be used.")
                return None
    return None
