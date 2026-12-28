from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = Path(os.environ.get("GNB_CONFIG", ROOT / "models.json"))
CUSTOM_CONFIG = Path(os.environ.get("GNB_CUSTOM_MODELS", ROOT / "custom_models.json"))


@dataclass
class Model:
    id: str
    name: str
    icon: str
    api_key: str = field(default="", repr=False)
    base_url: str = ""
    uid: str = ""
    custom: bool = False

    def __post_init__(self):
        if not self.uid:
            self.uid = self.id

    def to_public(self) -> dict:
        return {"model_id": self.id, "model_name": self.name, "icon": self.icon}

    def to_meta(self) -> dict:
        host = re.sub(r"^https?://", "", self.base_url or "").split("/")[0]
        return {
            "uid": self.uid,
            "id": self.id,
            "name": self.name,
            "icon": self.icon,
            "custom": self.custom,
            "host": host,
        }


def _mock_models() -> dict[str, Model]:
    icons = ["openai", "claude", "gemini", "deepseek", "qwen", "kimi", "mistral", "grok"]
    out = {}
    for i, icon in enumerate(icons):
        m = Model(id=f"mock/bot-{i + 1}", name=f"Bot {i + 1}", icon=icon)
        out[m.uid] = m
    return out


def _unique_uid(mid: str, taken) -> str:
    if mid not in taken:
        return mid
    n = 2
    while f"{mid}#{n}" in taken:
        n += 1
    return f"{mid}#{n}"


def read_custom(path: Path | None = None) -> list[dict]:
    p = path or CUSTOM_CONFIG
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8-sig")).get("models", [])


def write_custom(entries: list[dict], path: Path | None = None) -> None:
    p = path or CUSTOM_CONFIG
    p.write_text(json.dumps({"models": entries}, ensure_ascii=False, indent=2), encoding="utf-8")


def add_custom(entry: dict, path: Path | None = None) -> dict:
    entries = read_custom(path)
    taken = {e.get("uid") for e in entries} | set(load_models(allow_mock=True, include_custom=False))
    clean = {
        "id": entry["id"].strip(),
        "name": (entry.get("name") or entry["id"].split("/")[-1]).strip(),
        "icon": entry.get("icon") or "bot",
        "base_url": entry["base_url"].strip(),
        "api_key": entry.get("api_key", "").strip(),
    }
    clean["uid"] = _unique_uid(clean["id"], taken)
    entries.append(clean)
    write_custom(entries, path)
    return clean


def remove_custom(uid: str, path: Path | None = None) -> bool:
    entries = read_custom(path)
    kept = [e for e in entries if e.get("uid", e.get("id")) != uid]
    write_custom(kept, path)
    return len(kept) != len(entries)


def load_models(
    config_path: Path | str | None = None, allow_mock: bool = False, include_custom: bool = True, required: bool = True
) -> dict[str, Model]:
    path = Path(config_path) if config_path else DEFAULT_CONFIG
    models: dict[str, Model] = {}
    if path.exists():
        cfg = json.loads(path.read_text(encoding="utf-8-sig"))
        default_url = os.environ.get("GNB_BASE_URL") or cfg.get("base_url", "")
        default_key = os.environ.get(cfg.get("api_key_env", "GNB_API_KEY"), "")
        for m in cfg.get("models", []):
            key = os.environ.get(m["api_key_env"], "") if m.get("api_key_env") else m.get("api_key", "")
            uid = _unique_uid(m["id"], models)
            models[uid] = Model(
                id=m["id"],
                name=m.get("name") or m["id"].split("/")[-1],
                icon=m.get("icon", "openai"),
                api_key=key or default_key,
                base_url=m.get("base_url") or default_url,
                uid=uid,
            )
    elif allow_mock:
        models.update(_mock_models())
    if include_custom:
        for e in read_custom():
            uid = _unique_uid(e.get("uid") or e["id"], models)
            models[uid] = Model(
                id=e["id"],
                name=e.get("name") or e["id"],
                icon=e.get("icon", "bot"),
                api_key=e.get("api_key", ""),
                base_url=e.get("base_url", ""),
                uid=uid,
                custom=True,
            )
    if not models and required and not allow_mock:
        raise SystemExit(
            f"No models found. Copy models.example.json to {path.name}, or add models in the web UI (play_server.py)."
        )
    return models


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def resolve_models(selection: str, registry: dict[str, Model]) -> list[Model]:
    if selection.strip().lower() == "all":
        return list(registry.values())
    picked: list[Model] = []
    for token in [t.strip() for t in selection.split(",") if t.strip()]:
        nt = _norm(token)
        exact = [m for m in registry.values() if nt in (_norm(m.uid), _norm(m.id), _norm(m.name))]
        matches = exact or [m for m in registry.values() if nt in _norm(m.uid) or nt in _norm(m.name)]
        if not matches:
            raise SystemExit(f"No model matches '{token}'. Use --list to see options.")
        if len(matches) > 1:
            raise SystemExit(f"'{token}' is ambiguous: " + ", ".join(m.name for m in matches))
        if matches[0] not in picked:
            picked.append(matches[0])
    return picked
