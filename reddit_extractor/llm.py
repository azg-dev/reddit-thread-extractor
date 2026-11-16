"""Optional LLM step for the digest, over any OpenAI-compatible endpoint.

Configuration (environment variables):
  OPENAI_API_KEY   - API key (required for the LLM step). GROQ_API_KEY is used
                     as a fallback when OPENAI_API_KEY is unset.
  OPENAI_BASE_URL  - default https://api.groq.com/openai/v1
  OPENAI_MODEL     - default llama-3.3-70b-versatile

Standard library only.
"""
import json
import os
import urllib.request


def configured():
    return bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("GROQ_API_KEY"))


def chat(system, user, max_tokens=4000, temperature=0.2):
    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("LLM step requested but OPENAI_API_KEY/GROQ_API_KEY is not set")
    base = os.environ.get("OPENAI_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
    model = os.environ.get("OPENAI_MODEL", "llama-3.3-70b-versatile")
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }).encode()
    req = urllib.request.Request(
        base + "/chat/completions", data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode())
    return data["choices"][0]["message"]["content"]
