"""Adapter from the Day 06 agent/tool loop to the production API schema."""
import json
import re
from pathlib import Path

from chat import run_model_tool_loop, trim_history
from config import settings
from providers import make_provider
from tools import load_tool_declarations, to_openai_tools


ROOT = Path(__file__).resolve().parent
ARTIFACTS_DIR = ROOT / "artifacts"
SYSTEM_PROMPT = (ARTIFACTS_DIR / "system_prompt.md").read_text(encoding="utf-8")
TOOL_DECLARATIONS = load_tool_declarations(ARTIFACTS_DIR / "tools.yaml")
OPENAI_TOOLS = to_openai_tools(TOOL_DECLARATIONS)


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(cleaned)
    except Exception:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(cleaned[start : end + 1])
        except Exception:
            return None
    return None


def _normalize_profile(profile: dict | None) -> dict:
    normalized = dict(profile or {})
    normalized.setdefault("stage", "questioning")
    normalized.setdefault("symptoms", [])
    normalized.setdefault("confidence", 0)
    normalized.setdefault("confTier", "none")
    normalized.setdefault("missing", [])
    normalized.setdefault("facts", {})
    return normalized


def _messages(history: list[dict[str, str]], message: str) -> list[dict[str, str]]:
    clean_history = [
        {"role": item.get("role", "user"), "content": str(item.get("content", "")).strip()}
        for item in history
        if str(item.get("content", "")).strip()
    ]
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        *trim_history(clean_history, settings.history_window),
        {"role": "user", "content": message.strip()},
    ]


def _normalize_result(result: dict) -> dict:
    assistant_text = result.get("assistant_text") or ""
    parsed = _extract_json(assistant_text)
    if parsed and isinstance(parsed.get("events"), list):
        return {
            "events": parsed["events"],
            "profile": _normalize_profile(parsed.get("profile")),
            "assistant_text": assistant_text,
        }

    return {
        "events": [
            {
                "type": "message",
                "text": assistant_text or "Mình chưa thể xử lý câu trả lời lúc này.",
                "confirm": False,
            }
        ],
        "profile": _normalize_profile({"stage": "questioning"}),
        "assistant_text": assistant_text,
    }


def response_history_text(response: dict) -> str:
    parts: list[str] = []
    for event in response.get("events", []):
        if event.get("text"):
            parts.append(str(event["text"]))
        triage = event.get("triage")
        if isinstance(triage, dict):
            parts.append(json.dumps(triage, ensure_ascii=False))
        if event.get("type") == "emergency":
            parts.append("Emergency red flag detected; call 115 immediately.")
    return "\n".join(parts) or response.get("assistant_text", "")


def run_triage(history: list[dict[str, str]], message: str) -> dict:
    provider = make_provider(settings.triage_provider)
    selected_model = settings.triage_model or getattr(provider, "default_model", None)
    result = run_model_tool_loop(
        provider=provider,
        messages=_messages(history, message),
        tools=OPENAI_TOOLS,
        model=selected_model,
        max_tool_rounds=settings.max_tool_rounds,
    )
    normalized = _normalize_result(result)
    normalized["_meta"] = {
        "provider": settings.triage_provider,
        "model": selected_model,
        "toolRounds": len(result.get("rounds", [])),
    }
    return normalized
