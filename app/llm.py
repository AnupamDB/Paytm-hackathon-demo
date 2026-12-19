"""Qwen client. Uses Groq by default, or a local Ollama when LLM_BASE_URL points to one.
Every failure becomes LLMError so callers can fall back."""
import json
import os
import re
import time

import httpx

GROQ = "https://api.groq.com/openai/v1"


class LLMError(Exception):
    pass


class KeyRejected(LLMError):
    pass


REJECTED = "The AI service rejected the API key. It may have expired."
_skip_until = 0.0  # after a rejected key or a network failure the AI is skipped for a while, so screens stay fast
_problem = ""


def problem() -> str:
    """What is wrong with the AI service right now, or an empty string."""
    return _problem


def _hold(seconds: float, reason: str = "") -> None:
    global _skip_until, _problem
    _skip_until = time.monotonic() + seconds
    _problem = reason


def check() -> None:
    """Ask Groq once, at start-up, whether the key is accepted. Network trouble is not treated as a bad key."""
    if not (available() and on_groq()):
        return
    try:
        r = httpx.get(base_url() + "/models", headers={"Authorization": f"Bearer {key()}"}, timeout=30)
    except httpx.HTTPError:
        return
    if r.status_code == 401:
        _hold(600, REJECTED)


def base_url() -> str:
    return (os.getenv("LLM_BASE_URL") or GROQ).rstrip("/")


def on_groq() -> bool:
    return "groq.com" in base_url()


def key() -> str:
    return os.getenv("GROQ_API_KEY", "").strip()


def available() -> bool:
    return bool(key()) or not on_groq()


def models(images: bool) -> list[str]:
    main = os.getenv("LLM_MODEL") or "qwen/qwen3.8-27b"
    backup = os.getenv("LLM_BACKUP_MODEL", "openai/gpt-oss-120b")  # text only
    return [main, backup] if on_groq() and backup and backup != main and not images else [main]


def _call(model: str, messages: list, as_json: bool) -> str:
    body = {"model": model, "messages": messages, "temperature": 0, "max_completion_tokens": 3000}
    if as_json:
        body["response_format"] = {"type": "json_object"}
    if on_groq():
        if "gpt-oss" in model:
            body["reasoning_effort"] = "low"
        elif "qwen" in model:  # Groq rejects JSON mode unless Qwen's reasoning is hidden
            body |= {"reasoning_effort": "none", "reasoning_format": "hidden"}
    headers = {"Authorization": f"Bearer {key()}"} if on_groq() else {}
    try:
        r = httpx.post(base_url() + "/chat/completions", json=body, headers=headers, timeout=60)
    except httpx.HTTPError as e:
        _hold(60)
        raise LLMError("The AI service could not be reached.") from e
    if r.status_code == 401:
        _hold(600, REJECTED)
        raise KeyRejected(REJECTED)
    if r.status_code != 200:
        reasons = {404: f"The model {model} is not available.",
                   429: "The AI service's rate limit was reached."}
        raise LLMError(reasons.get(r.status_code, f"The AI service returned error {r.status_code}."))
    try:
        content = r.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise LLMError("The AI reply could not be read.") from e
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()
    if not content:
        raise LLMError("The AI reply was empty.")
    _hold(0)  # it worked, so any earlier trouble is over
    return content


def _first_success(messages: list, images: bool, as_json: bool, convert):
    if not available():
        raise LLMError("No Groq API key is set.")
    if time.monotonic() < _skip_until:
        raise LLMError(_problem or "The AI service was not working a moment ago.")
    error = None
    for model in models(images):
        try:
            return convert(_call(model, messages, as_json))
        except KeyRejected:
            raise  # the backup model needs the same key
        except LLMError as e:
            error = error or e
    raise error


def chat(messages: list) -> str:
    return _first_success(messages, False, False, str)


def chat_json(messages: list, images: bool = False) -> dict:
    def convert(content):
        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            raise LLMError("The AI reply was not valid JSON.") from e
        if not isinstance(data, dict):
            raise LLMError("The AI reply had the wrong shape.")
        return data
    return _first_success(messages, images, True, convert)
