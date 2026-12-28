from __future__ import annotations

import asyncio
import json
import random
import re
import time
from collections import defaultdict

import httpx

from .models import Model


def _endpoint(model: Model) -> str:
    base = (model.base_url or "").rstrip("/")
    if not base:
        raise LLMError(f"No base_url configured for {model.id}")
    return base if base.endswith("/chat/completions") else base + "/chat/completions"


class LLMError(Exception):
    pass


def _extract_text(message: dict) -> tuple[str, str]:
    content = message.get("content")
    if isinstance(content, list):
        text = "\n".join(str(p.get("text", "")) for p in content if isinstance(p, dict) and p.get("type") == "text")
    else:
        text = content or ""
    reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
    if not isinstance(reasoning, str):
        reasoning = json.dumps(reasoning, ensure_ascii=False)
    return text.strip(), reasoning.strip()


class LLMClient:
    def __init__(self, per_model_concurrency: int = 3, timeout: float = 180.0, max_retries: int = 5):
        self.http = httpx.AsyncClient(timeout=timeout, limits=httpx.Limits(max_connections=96))
        self.max_retries = max_retries
        self.per_model_concurrency = per_model_concurrency
        self._sems: dict[str, asyncio.Semaphore] = {}
        self._no_temperature: set[str] = set()
        self.usage = defaultdict(lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "errors": 0})

    def _sem(self, model_id: str) -> asyncio.Semaphore:
        if model_id not in self._sems:
            self._sems[model_id] = asyncio.Semaphore(self.per_model_concurrency)
        return self._sems[model_id]

    async def close(self):
        await self.http.aclose()

    async def chat(
        self, model: Model, messages: list[dict], temperature: float = 0.7, max_tokens: int = 3000, form=None
    ):
        last_err = ""
        async with self._sem(model.uid):
            for attempt in range(1, self.max_retries + 1):
                payload = {"model": model.id, "messages": messages, "max_tokens": max_tokens}
                if model.uid not in self._no_temperature:
                    payload["temperature"] = temperature
                t0 = time.perf_counter()
                try:
                    r = await self.http.post(
                        _endpoint(model),
                        headers={"Authorization": f"Bearer {model.api_key}", "Content-Type": "application/json"},
                        json=payload,
                    )
                    if (
                        r.status_code == 400
                        and "temperature" in r.text.lower()
                        and model.uid not in self._no_temperature
                    ):
                        self._no_temperature.add(model.uid)
                        continue
                    if r.status_code == 429 or r.status_code >= 500:
                        last_err = f"HTTP {r.status_code}: {r.text[:200]}"
                        await asyncio.sleep(min(30, 2**attempt) + random.random())
                        continue
                    if r.status_code >= 400:
                        raise LLMError(f"HTTP {r.status_code}: {r.text[:300]}")
                    data = r.json()
                    choice = (data.get("choices") or [{}])[0]
                    text, reasoning = _extract_text(choice.get("message") or {})
                    usage = data.get("usage") or {}
                    u = self.usage[model.uid]
                    u["calls"] += 1
                    u["prompt_tokens"] += int(usage.get("prompt_tokens") or 0)
                    u["completion_tokens"] += int(usage.get("completion_tokens") or 0)
                    if not text and not reasoning:
                        last_err = "empty response"
                        await asyncio.sleep(1 + random.random())
                        continue
                    return (
                        text,
                        reasoning,
                        {
                            "latency_s": round(time.perf_counter() - t0, 2),
                            "prompt_tokens": usage.get("prompt_tokens"),
                            "completion_tokens": usage.get("completion_tokens"),
                            "attempt": attempt,
                        },
                    )
                except (httpx.TransportError, httpx.TimeoutException, json.JSONDecodeError) as e:
                    last_err = f"{type(e).__name__}: {e}"
                    await asyncio.sleep(min(30, 2**attempt) + random.random())
            self.usage[model.uid]["errors"] += 1
            raise LLMError(last_err or "unknown error")


class MockLLM:

    def __init__(self, seed: int = 0):
        self.rng = random.Random(seed)
        self.usage = defaultdict(lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "errors": 0})

    async def close(self):
        pass

    def _marker(self, prompt: str, key: str) -> list[str]:
        m = re.search(rf"^{key}:\s*(.+)$", prompt, flags=re.M)
        return [x.strip() for x in m.group(1).split(",")] if m else []

    def _from_form(self, form: dict) -> dict:
        out = {"thought": "[mock] random move"}
        for f in form["fields"]:
            t = f["type"]
            if t == "text":
                if f.get("optional") and self.rng.random() < 0.3:
                    continue
                out[f["key"]] = (
                    self.rng.choice(["banana", "ocean", "rocket", "shadow", "pickle"])
                    if f.get("max_words", 40) <= 1
                    else self.rng.choice(
                        ["I have a feeling about this.", "Trust me on this one.", "Interesting move, very interesting."]
                    )
                )
            elif t == "choice":
                out[f["key"]] = self.rng.choice(f["options"])
            elif t == "multi":
                k = self.rng.randint(f["min"], f["max"])
                out[f["key"]] = self.rng.sample(f["options"], k)
            elif t == "number":
                out[f["key"]] = self.rng.randint(f["min"], f["max"])
        return out

    async def chat(
        self, model: Model, messages: list[dict], temperature: float = 0.7, max_tokens: int = 3000, form=None
    ):
        await asyncio.sleep(0)
        prompt = messages[-1]["content"]
        self.usage[model.uid]["calls"] += 1
        if form:
            return (
                json.dumps(self._from_form(form)),
                "",
                {"latency_s": 0, "prompt_tokens": 0, "completion_tokens": 0, "attempt": 1},
            )
        action = (self._marker(prompt, "ACTION") or ["speak"])[0]
        targets = self._marker(prompt, "VALID_TARGETS")
        size = int((self._marker(prompt, "TEAM_SIZE") or ["0"])[0])
        thought = f"[mock] {model.name} thinking about {action}."
        if action == "describe":
            obj = {
                "thought": thought,
                "am_i_undercover": self.rng.choice(["yes", "no", "unsure"]),
                "description": self.rng.choice(
                    ["Often enjoyed in the morning.", "Comes in many varieties.", "Something people talk about a lot."]
                ),
            }
        elif action == "vote_eliminate":
            obj = {"thought": thought, "am_i_undercover": "unsure", "vote": self.rng.choice(targets)}
        elif action == "propose":
            obj = {"thought": thought, "team": self.rng.sample(targets, size), "speech": "I propose this team."}
        elif action == "team_vote":
            obj = {"thought": thought, "vote": self.rng.choice(["approve", "approve", "reject"])}
        elif action == "quest":
            obj = {"thought": thought, "card": self.rng.choice(["success", "fail"])}
        elif action in ("assassinate", "suggest_merlin"):
            key = "target" if action == "assassinate" else "suggestion"
            obj = {"thought": thought, key: self.rng.choice(targets), "speech": "I think it's them."}
        else:
            obj = {"thought": thought, "speech": "I have my suspicions, let's be careful."}
        return json.dumps(obj), "", {"latency_s": 0, "prompt_tokens": 0, "completion_tokens": 0, "attempt": 1}
