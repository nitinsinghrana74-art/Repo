"""Gemini REST client with model fallback on quota errors (free tier)."""
import json
import os
import time

import requests

MODEL_FALLBACK = ["gemini-2.0-flash-lite", "gemini-2.0-flash", "gemini-2.5-flash", "gemini-flash-lite-latest"]
_last_call = 0.0


def generate(system: str, data: str, model: str = "", rate_limit: float = 7.0) -> dict:
    """Instructions go in the system prompt; scraped text only ever goes in `data`. Returns JSON or {}."""
    global _last_call
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return {}
    wait = rate_limit - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()
    models = [model] + [m for m in MODEL_FALLBACK if m != model] if model else MODEL_FALLBACK
    for m in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": data}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2,
                                 "maxOutputTokens": 4096},
        }
        try:
            r = requests.post(url, json=payload, headers={"x-goog-api-key": key}, timeout=60)
        except requests.RequestException:
            return {}
        if r.status_code == 200:
            return _parse(r)
        if r.status_code in (429, 404, 503):
            time.sleep(1)
            continue
        print(f"    ! Gemini {m}: HTTP {r.status_code}")
        return {}
    return {}


def _parse(r) -> dict:
    try:
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
        return json.loads(text)
    except (KeyError, IndexError, ValueError):
        return {}
