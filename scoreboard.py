"""Persistent high-score table for Pacboy.

Scores are stored as JSON in ``scores.json`` next to this file. The table keeps
the best ``MAX_SCORES`` entries, ranked by score (desc) then clear time (asc).
All file errors are swallowed so the game never crashes over a missing or
corrupt scores file.
"""

import json
import os

SCORES_PATH = os.path.join(os.path.dirname(__file__), "scores.json")
MAX_SCORES = 10


def load_scores():
    """Return the saved score entries (possibly empty), already sorted."""
    try:
        with open(SCORES_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    clean = [e for e in data
             if isinstance(e, dict) and "name" in e and "score" in e]
    clean.sort(key=_sort_key)
    return clean[:MAX_SCORES]


def add_score(name, score, time_ms, level=1, difficulty=""):
    """Append a result, persist the trimmed/sorted table, and return it.

    Returns ``(scores, entry)`` where ``entry`` is the newly added dict (use it
    to highlight the player's own row; it may be absent from ``scores`` if it
    didn't make the top ``MAX_SCORES``).
    """
    entry = {"name": str(name), "score": int(score), "time_ms": int(time_ms),
             "level": int(level), "difficulty": str(difficulty)}
    scores = load_scores()
    scores.append(entry)
    scores.sort(key=_sort_key)
    scores = scores[:MAX_SCORES]
    try:
        with open(SCORES_PATH, "w", encoding="utf-8") as f:
            json.dump(scores, f, indent=2)
    except OSError:
        pass
    return scores, entry


def _sort_key(entry):
    # Highest score first; ties broken by faster (smaller) time.
    return (-int(entry.get("score", 0)), int(entry.get("time_ms", 1 << 62)))
