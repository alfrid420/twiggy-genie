"""Groq LLM client for Genie (OpenAI-compatible chat completions).

The LLM only UNDERSTANDS the user and PROPOSES a structured intent.
It never touches the cart, orders, profile, or guardrails: app/genie.py
executes every proposal through the same core/store code, clamped to the
saved profile, with preview + explicit confirm before any order.

Config from environment only:
- GROQ_API_KEY  (secret; never in code/repo - set it in Render/host env)
- GROQ_MODEL    (optional; default a fast free-tier Llama model)

No key -> from_env() returns None and Genie uses its deterministic parser,
so tests/evals run offline and the app never breaks.
"""

import json
import os
import urllib.request

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "llama-3.1-8b-instant"


class GroqClient:
    """Minimal client: messages in, parsed JSON dict out.

    `opener` is injectable so tests can fake the HTTP call with no network
    and no real key.
    """

    def __init__(self, api_key, model=None, opener=None, timeout=20):
        self.api_key = api_key
        self.model = model or DEFAULT_MODEL
        self.opener = opener or urllib.request.urlopen
        self.timeout = timeout

    @classmethod
    def from_env(cls):
        api_key = os.environ.get("GROQ_API_KEY", "").strip()
        if not api_key:
            return None
        return cls(api_key, model=os.environ.get("GROQ_MODEL", "").strip() or None)

    def __call__(self, messages):
        """Send chat messages; return the model's JSON object as a dict."""
        payload = json.dumps({
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }).encode("utf-8")
        request = urllib.request.Request(
            GROQ_URL, data=payload, method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}"})
        with self.opener(request, timeout=self.timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("LLM did not return a JSON object")
        return parsed
