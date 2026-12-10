"""Session store: every repurpose run is saved so nothing is lost.

Data lives in one JSON file (default ``repurposer-data.json`` in the
current directory, overridable with ``--data``). Writes are atomic --
write to a temp file, then rename -- and a ``.bak`` copy of the previous
version is kept, so a crash mid-save can never corrupt the history.

A session records the source (title/topic/word count), the platforms
produced, the hook used, and the scores, so ``history`` and ``stats``
can answer "what did I repurpose this month?" without re-running.
"""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone

DEFAULT_DATA_FILE = "repurposer-data.json"


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_store() -> dict:
    return {"version": 1, "sessions": []}


def load_store(path: str) -> dict:
    """Load the store, returning an empty store for a missing file."""
    if not os.path.exists(path):
        return new_store()
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or "sessions" not in data:
        raise ValueError(f"Data file {path} is not a valid repurposer store.")
    return data


def save_store(path: str, store: dict) -> None:
    """Atomic save: temp file + rename, keeping a .bak of the old file."""
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        dir=directory, prefix=".repurposer-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(store, handle, indent=2, ensure_ascii=False)
        if os.path.exists(path):
            os.replace(path, path + ".bak")
        os.replace(tmp_path, path)
    except BaseException:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def add_session(store: dict, *, source_title: str, topic: str,
                word_count: int, platforms: list, hook_style: str,
                scores: dict, source_file: str = "") -> dict:
    """Append a session and return it (with its id and timestamp)."""
    session = {
        "id": uuid.uuid4().hex[:8],
        "created_at": _utcnow_iso(),
        "source_title": source_title,
        "source_file": source_file,
        "topic": topic,
        "word_count": word_count,
        "platforms": sorted(platforms),
        "hook_style": hook_style,
        "scores": scores,
    }
    store["sessions"].append(session)
    return session


def list_sessions(store: dict, limit: int = 10) -> list:
    """Most recent sessions first."""
    return list(reversed(store["sessions"]))[:limit]


def get_session(store: dict, session_id: str) -> dict | None:
    for session in store["sessions"]:
        if session["id"] == session_id:
            return session
    return None


def compute_stats(store: dict) -> dict:
    """Totals across all sessions: counts, average score, best platform."""
    sessions = store["sessions"]
    platform_counts: dict = {}
    platform_scores: dict = {}
    total_words = 0
    for session in sessions:
        total_words += session.get("word_count", 0)
        for platform in session.get("platforms", []):
            platform_counts[platform] = platform_counts.get(platform, 0) + 1
            score = session.get("scores", {}).get(platform)
            if isinstance(score, (int, float)):
                platform_scores.setdefault(platform, []).append(score)
    averages = {
        platform: round(sum(values) / len(values), 1)
        for platform, values in platform_scores.items()
    }
    best_platform = (
        max(averages, key=lambda p: averages[p]) if averages else None
    )
    all_scores = [s for values in platform_scores.values() for s in values]
    return {
        "total_sessions": len(sessions),
        "total_source_words": total_words,
        "total_outputs": sum(platform_counts.values()),
        "platform_counts": platform_counts,
        "average_score_by_platform": averages,
        "overall_average_score": (
            round(sum(all_scores) / len(all_scores), 1) if all_scores else None
        ),
        "best_platform": best_platform,
    }
