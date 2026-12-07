from __future__ import annotations

import json
import os
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

from . import store
from .suggest import suggest_next_roast

DEFAULT_LLM_ENDPOINT = "http://localhost:11434/v1/chat/completions"
DEFAULT_LLM_MODEL = "llama3.2"


class LlmError(Exception):
    """Raised when an optional OpenAI-compatible summary request fails."""


def _tasting_notes(
    conn: sqlite3.Connection, roasts: List[Dict[str, Any]]
) -> List[str]:
    notes: List[str] = []
    for roast in roasts:
        if roast["notes"]:
            notes.append(f"Roast #{roast['id']} ({roast['roast_date']}): {roast['notes']}")
    roast_ids = {int(roast["id"]) for roast in roasts}
    for cupping in store.list_cuppings(conn):
        if int(cupping["roast_id"]) not in roast_ids:
            continue
        if cupping["notes"]:
            notes.append(
                f"Cupping for roast #{cupping['roast_id']} ({cupping['cupped_on']}): "
                f"{cupping['notes']}"
            )
    return notes


def build_local_summary(
    conn: sqlite3.Connection, lot_id: Optional[int] = None
) -> Dict[str, Any]:
    suggestion = suggest_next_roast(conn, lot_id)
    roasts = store.list_roasts(conn, lot_id)
    notes = _tasting_notes(conn, roasts)

    roast_word = "roast" if suggestion["sample_size"] == 1 else "roasts"
    lines = [f"Roast summary for {suggestion['scope']}"]
    lines.append(
        f"{suggestion['sample_size']} {roast_word} logged; "
        f"{suggestion['cupped_sample_size']} cupped."
    )
    if suggestion["avg_weight_loss_pct"] is not None:
        lines.append(
            "Average weight loss: {:.1f}% (range {:.1f}-{:.1f}%).".format(
                float(suggestion["avg_weight_loss_pct"]),
                float(suggestion["min_weight_loss_pct"]),
                float(suggestion["max_weight_loss_pct"]),
            )
        )
    if suggestion["avg_cup_total"] is not None:
        lines.append(f"Average cupping score: {float(suggestion['avg_cup_total']):.1f}/80.")
    if suggestion["best_roast"] is not None:
        best = suggestion["best_roast"]
        lines.append(
            "Best cupped roast: #{} on {}, {:.1f}/80 at {:.1f}% weight loss.".format(
                best["id"],
                best["roast_date"],
                float(best["avg_cup_total"]),
                float(best["weight_loss_pct"]),
            )
        )
    lines.append(f"Trend: {suggestion['trend']}.")

    if notes:
        lines.append("Tasting notes:")
        lines.extend(f"- {note}" for note in notes[:12])

    lines.append("Next-roast suggestions:")
    lines.extend(f"- {item}" for item in suggestion["recommendations"])

    return {
        "scope": suggestion["scope"],
        "text": "\n".join(lines),
        "notes": notes,
        "suggestion": suggestion,
    }


def _validate_endpoint(endpoint: str) -> str:
    parsed = urllib.parse.urlparse(endpoint)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise LlmError("LLM endpoint must be an http or https URL")
    return endpoint


def summarize_with_llm(
    local_text: str,
    endpoint: str = DEFAULT_LLM_ENDPOINT,
    model: str = DEFAULT_LLM_MODEL,
    api_key: Optional[str] = None,
    timeout: float = 30.0,
) -> str:
    endpoint = _validate_endpoint(endpoint)
    prompt = (
        "You are a concise home coffee roasting assistant. Use only the log below. "
        "Write 3-5 short bullet points that summarize tasting notes and roast trends, "
        "then one bullet with the single most useful next-roast adjustment. "
        "Do not invent measurements or claim medical benefits.\n\n"
        f"{local_text}"
    )
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You summarize coffee roast logs accurately and briefly.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "stream": False,
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise LlmError(f"could not reach LLM endpoint: {exc}") from None

    try:
        data = json.loads(body)
        content = data["choices"][0]["message"]["content"]
    except (json.JSONDecodeError, KeyError, IndexError, TypeError):
        raise LlmError("LLM endpoint returned an unexpected response") from None
    if not isinstance(content, str) or not content.strip():
        raise LlmError("LLM endpoint returned an empty summary")
    return content.strip()


def llm_settings() -> Dict[str, Optional[str]]:
    return {
        "endpoint": os.environ.get("COFFEE_ROAST_LLM_ENDPOINT", DEFAULT_LLM_ENDPOINT),
        "model": os.environ.get("COFFEE_ROAST_LLM_MODEL", DEFAULT_LLM_MODEL),
        "api_key": os.environ.get("COFFEE_ROAST_API_KEY") or None,
    }
