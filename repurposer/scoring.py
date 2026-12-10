"""Platform-fit scoring: does this output actually work on its platform?

Each repurposed piece gets a 0-100 score with a grade and concrete
suggestions. The rules are transparent (see docs/PLATFORMS.md) so a user
can see exactly why a post scored 72 and what to fix -- no black box.
"""

from __future__ import annotations

import re

from .hooks import score_hook
from .platforms import (
    INSTAGRAM_MAX_HASHTAGS,
    LINKEDIN_MAX_HASHTAGS,
    LINKEDIN_MAX_WORDS,
    LINKEDIN_MIN_WORDS,
    X_TWEET_MAX,
)

GRADES = (
    (90, "A — ready to post"),
    (75, "B — good, minor tweaks"),
    (60, "C — usable, needs edits"),
    (40, "D — weak, rework it"),
    (0, "F — start over"),
)


def grade_for(score: int) -> str:
    for threshold, label in GRADES:
        if score >= threshold:
            return label
    return GRADES[-1][1]


def _has_question(text: str) -> bool:
    return "?" in text


def _has_cta(text: str) -> bool:
    cta_words = (
        "follow", "comment", "share", "save", "subscribe", "download",
        "try", "check", "read", "watch", "dm", "message", "click",
        "join", "sign up", "tell me", "what's your experience",
        "your experience", "your thoughts", "your take",
    )
    lowered = text.lower()
    return any(w in lowered for w in cta_words)


def score_linkedin(text: str, word_count: int, hashtags: list) -> tuple:
    """LinkedIn: 100-250 words, a question, <= 5 hashtags, a hook."""
    score = 0
    suggestions = []
    if LINKEDIN_MIN_WORDS <= word_count <= LINKEDIN_MAX_WORDS:
        score += 35
    elif word_count < LINKEDIN_MIN_WORDS:
        score += max(0, int(35 * word_count / LINKEDIN_MIN_WORDS))
        suggestions.append(
            f"Add ~{LINKEDIN_MIN_WORDS - word_count} more words "
            "(LinkedIn posts perform best at 100-250 words)."
        )
    else:
        score += 15
        suggestions.append(
            f"Trim ~{word_count - LINKEDIN_MAX_WORDS} words "
            "(over 250 words loses readers)."
        )
    if _has_question(text):
        score += 20
    else:
        suggestions.append("End with a question to invite comments.")
    if 1 <= len(hashtags) <= LINKEDIN_MAX_HASHTAGS:
        score += 15
    else:
        suggestions.append("Use 3-5 hashtags, not more.")
    if _has_cta(text):
        score += 15
    else:
        suggestions.append("Add a call to action (follow, comment, save).")
    lines = [line for line in text.split("\n") if line.strip()]
    if lines and score_hook(lines[0]) >= 55:
        score += 15
    else:
        suggestions.append("Strengthen the first line -- it is the hook.")
    return min(100, score), suggestions


def score_x_thread(tweets: list) -> tuple:
    """X thread: every tweet <= 280 chars, 3-12 tweets, hook + CTA."""
    score = 0
    suggestions = []
    over = [t for t in tweets if len(t) > X_TWEET_MAX]
    if not over:
        score += 40
    else:
        suggestions.append(f"{len(over)} tweet(s) exceed 280 characters.")
    if 3 <= len(tweets) <= 12:
        score += 20
    elif len(tweets) < 3:
        score += 5
        suggestions.append("A thread needs at least 3 tweets to tell the story.")
    else:
        score += 10
        suggestions.append("Over 12 tweets loses readers -- tighten it.")
    if tweets and score_hook(tweets[0]) >= 55:
        score += 20
    else:
        suggestions.append("Make the first tweet a stronger hook.")
    if tweets and _has_cta(tweets[-1]):
        score += 20
    else:
        suggestions.append("End the thread with a call to action.")
    return min(100, score), suggestions


def score_instagram(text: str, hashtags: list) -> tuple:
    """Instagram: hook first, readable length, 5-10 hashtags."""
    score = 0
    suggestions = []
    if 100 <= len(text) <= 2200:
        score += 30
    elif len(text) < 100:
        score += 10
        suggestions.append("Caption is very short -- add one useful detail.")
    else:
        score += 15
        suggestions.append("Caption is long -- cut it under 2,200 characters.")
    if 5 <= len(hashtags) <= INSTAGRAM_MAX_HASHTAGS:
        score += 25
    elif hashtags:
        score += 10
        suggestions.append("Use 5-10 hashtags for reach.")
    else:
        suggestions.append("Add hashtags -- Instagram discovery needs them.")
    if _has_cta(text):
        score += 20
    else:
        suggestions.append("Add a call to action (save, share, comment).")
    lines = [line for line in text.split("\n") if line.strip()]
    if lines and score_hook(lines[0]) >= 55:
        score += 25
    else:
        suggestions.append("Open with a stronger first line.")
    return min(100, score), suggestions


def score_newsletter(text: str, word_count: int) -> tuple:
    """Newsletter: subject lines present, 100-600 words, CTA present."""
    score = 0
    suggestions = []
    if 100 <= word_count <= 600:
        score += 40
    elif word_count < 100:
        score += 15
        suggestions.append("Add more substance -- a section needs 100+ words.")
    else:
        score += 20
        suggestions.append("Trim under 600 words for a newsletter section.")
    if _has_cta(text):
        score += 30
    else:
        suggestions.append("Add a call to action.")
    if re.search(r"\b(here'?s|how|why|what)\b", text[:200], re.IGNORECASE):
        score += 30
    else:
        suggestions.append("Open with a hook or a clear promise.")
    return min(100, score), suggestions


def score_video(text: str, beats: list, estimated_seconds: int = 0) -> tuple:
    """Video script: titles + hook + 2-4 beats + outro."""
    score = 0
    suggestions = []
    if 2 <= len(beats) <= 4:
        score += 40
    else:
        suggestions.append("Aim for 3 clear beats in the script.")
    if "HOOK" in text:
        score += 25
    else:
        suggestions.append("Add an explicit 15-second hook.")
    if "OUTRO" in text or "CTA" in text:
        score += 20
    else:
        suggestions.append("Add an outro with a call to action.")
    if "TITLE" in text:
        score += 15
    else:
        suggestions.append("Add title options for the video.")
    return min(100, score), suggestions


def score_output(platform: str, output: dict) -> dict:
    """Score one platform output. Returns score, grade, suggestions."""
    text = output.get("text", "")
    if platform == "linkedin":
        score, suggestions = score_linkedin(
            text, output.get("word_count", 0), output.get("hashtags", []))
    elif platform == "x_thread":
        score, suggestions = score_x_thread(output.get("tweets", []))
    elif platform == "instagram":
        score, suggestions = score_instagram(text, output.get("hashtags", []))
    elif platform == "facebook":
        score, suggestions = score_instagram(text, output.get("hashtags", []))
        score = min(100, score + 5)  # Facebook is forgiving on hashtags
    elif platform == "newsletter":
        score, suggestions = score_newsletter(
            text, output.get("word_count", 0))
    elif platform in ("video_script", "short_video"):
        score, suggestions = score_video(
            text, output.get("beats", []),
            output.get("estimated_seconds", 0))
    else:
        score, suggestions = 0, [f"Unknown platform '{platform}'."]
    return {
        "platform": platform,
        "score": score,
        "grade": grade_for(score),
        "suggestions": suggestions,
    }
