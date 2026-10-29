import json
import logging
import time
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from fastapi import HTTPException

from app.core.config import settings


logger = logging.getLogger(__name__)
_request_count = 0
_count_lock = Lock()


def selected_provider() -> str:
    provider = settings.AI_PROVIDER.strip().lower()
    if provider == "gemini" and not settings.GEMINI_API_KEY and settings.GROQ_API_KEY:
        return "groq"
    if provider == "groq" and not settings.GROQ_API_KEY and settings.GEMINI_API_KEY:
        return "gemini"
    return provider


def get_request_count() -> int:
    with _count_lock:
        return _request_count


def _http_error_detail(status_code: int) -> str:
    if status_code == 401:
        return "The AI provider rejected the configured API key. Check the provider key in backend/.env."
    if status_code == 403:
        return "The AI provider denied this request. Check project access, billing, and model permissions."
    if status_code == 404:
        return "The configured AI model was not found. Check GEMINI_MODEL or GROQ_MODEL in backend/.env."
    if status_code == 429:
        return "The AI provider is rate-limiting requests or the project has reached its quota. Please wait and check provider usage."
    if status_code == 503:
        return "The AI provider or selected model is temporarily unavailable. Please retry in a moment."
    if 500 <= status_code < 600:
        return "The AI provider is temporarily unavailable. Please retry."
    return f"The AI provider rejected the request (HTTP {status_code}). Check the configured model and request settings."


def _network_error_detail(error: URLError | TimeoutError | OSError) -> str:
    reason = error.reason if isinstance(error, URLError) else error
    if isinstance(reason, TimeoutError):
        return (
            "The AI provider did not respond within the configured timeout. "
            "Check provider availability and AI_REQUEST_TIMEOUT_SECONDS."
        )
    return (
        "The backend could not connect to the AI provider. Check the server's "
        "internet connection, DNS, and firewall settings."
    )


def generate_text(prompt: str) -> str:
    global _request_count
    provider = selected_provider()
    if provider not in {"gemini", "groq"}:
        raise HTTPException(status_code=503, detail="AI_PROVIDER must be gemini or groq.")

    if provider == "gemini":
        if not settings.GEMINI_API_KEY:
            raise HTTPException(
                status_code=503,
                detail="AI is not configured. Set GEMINI_API_KEY in backend/.env.",
            )
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{quote(settings.GEMINI_MODEL, safe='')}:generateContent"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4},
        }
    else:
        if not settings.GROQ_API_KEY:
            raise HTTPException(
                status_code=503,
                detail="AI is not configured. Set GEMINI_API_KEY or GROQ_API_KEY in backend/.env.",
            )
        url = "https://api.groq.com/openai/v1/chat/completions"
        payload = {
            "model": settings.GROQ_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.4,
        }

    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            **(
                {"Authorization": f"Bearer {settings.GROQ_API_KEY}"}
                if provider == "groq"
                else {"x-goog-api-key": settings.GEMINI_API_KEY}
            ),
        },
        method="POST",
    )

    for attempt in range(settings.AI_MAX_RETRIES + 1):
        try:
            with _count_lock:
                _request_count += 1
            with urlopen(request, timeout=settings.AI_REQUEST_TIMEOUT_SECONDS) as response:
                result = json.loads(response.read().decode("utf-8"))
            if provider == "gemini":
                text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
            else:
                text = result["choices"][0]["message"]["content"].strip()
            if not text:
                raise ValueError("The AI provider returned an empty response.")
            return text
        except HTTPError as exc:
            retryable = exc.code == 429 or 500 <= exc.code < 600
            if retryable and attempt < settings.AI_MAX_RETRIES:
                time.sleep(0.5 * (2**attempt))
                continue
            logger.warning("AI provider returned HTTP %s.", exc.code)
            raise HTTPException(
                status_code=502,
                detail=_http_error_detail(exc.code),
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            if attempt < settings.AI_MAX_RETRIES:
                time.sleep(0.5 * (2**attempt))
                continue
            logger.exception("AI provider request failed.")
            raise HTTPException(
                status_code=504,
                detail=_network_error_detail(exc),
            ) from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            logger.exception("AI provider returned an invalid response.")
            raise HTTPException(
                status_code=502,
                detail="The AI provider returned an invalid response. Please retry.",
            ) from exc

    raise HTTPException(status_code=502, detail="AI request failed. Please retry.")
