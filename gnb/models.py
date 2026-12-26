from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG = Path(os.environ.get("GNB_CONFIG", Path(__file__).resolve().parent.parent / "models.json"))


@dataclass
class Model:
    id: str
    name: str
    icon: str
    api_key: str = field(default="", repr=False)
    base_url: str = ""

    def to_public(self) -> dict:
        return {"model_id": self.id, "model_name": self.name, "icon": self.icon}


def _mock_models() -> dict[str, Model]:
    icons = ["openai", "claude", "gemini", "deepseek", "qwen", "kimi", "mistral", "grok"]
    return {
        f"mock/bot-{i + 1}": Model(id=f"mock/bot-{i + 1}", name=f"Bot {i + 1}", icon=icon)
        for i, icon in enumerate(icons)
    }


def load_models(config_path: Path | str | None = None, allow_mock: bool = False) -> dict[str, Model]:
    path = Path(config_path) if config_path else DEFAULT_CONFIG
    if not path.exists():
        if allow_mock:
            return _mock_models()
        raise SystemExit(f"Model config not found: {path}. Copy models.example.json to models.json and edit it.")
    cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    default_url = os.environ.get("GNB_BASE_URL") or cfg.get("base_url", "")
    default_key = os.environ.get(cfg.get("api_key_env", "GNB_API_KEY"), "")
    models: dict[str, Model] = {}
    for m in cfg.get("models", []):
        key = os.environ.get(m["api_key_env"], "") if m.get("api_key_env") else m.get("api_key", "")
        models[m["id"]] = Model(
            id=m["id"],
            name=m.get("name") or m["id"].split("/")[-1],
            icon=m.get("icon", "openai"),
            api_key=key or default_key,
            base_url=m.get("base_url") or default_url,
        )
    if not models:
        raise SystemExit(f"No models defined in {path}.")
    return models


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def resolve_models(selection: str, registry: dict[str, Model]) -> list[Model]:
    if selection.strip().lower() == "all":
        return list(registry.values())
    picked: list[Model] = []
    for token in [t.strip() for t in selection.split(",") if t.strip()]:
        nt = _norm(token)
        exact = [m for m in registry.values() if _norm(m.id) == nt or _norm(m.name) == nt]
        matches = exact or [m for m in registry.values() if nt in _norm(m.id) or nt in _norm(m.name)]
        if not matches:
            raise SystemExit(f"No model matches '{token}'. Use --list to see options.")
        if len(matches) > 1:
            raise SystemExit(f"'{token}' is ambiguous: " + ", ".join(m.name for m in matches))
        if matches[0] not in picked:
            picked.append(matches[0])
    return picked
