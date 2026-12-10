"""Platform formatters: turn one analysis into native content per platform.

Each formatter knows its platform's rules -- LinkedIn's long-form style,
X's 280-character tweets, Instagram's caption + hashtag habits, the
newsletter's subject-line + body shape, and the video script's timed
beats -- and reshapes the SAME key points to fit them. Nothing is
invented: every line comes from the source analysis (key points, quotes,
stats, topic) or from the hook generator.

Platforms and their rules (kept in docs/PLATFORMS.md too):

- linkedin: 100-250 words, hook + short lines, key points, a question,
  max 5 hashtags, no link in the first line.
- x_thread: tweets of max 280 chars, numbered 1/N, hook tweet first,
  final tweet is the CTA.
- instagram: caption with line breaks, hook first, 5-10 hashtags at end.
- facebook: conversational, shorter than LinkedIn, ends with a question.
- newsletter: 3 subject-line options + intro + key points + CTA.
- video_script: 3-5 minute video -- title options, 15-second hook,
  3 beats, outro CTA.
- short_video: 30s or 60s vertical video -- timed beats, on-screen text.
"""

from __future__ import annotations

import re

from .analyze import Analysis
from .hooks import generate_hook

# Platform character/word budgets.
X_TWEET_MAX = 280
LINKEDIN_MIN_WORDS = 100
LINKEDIN_MAX_WORDS = 250
INSTAGRAM_MAX_HASHTAGS = 10
LINKEDIN_MAX_HASHTAGS = 5


def hashtags_for(analysis: Analysis, limit: int) -> list:
    """Hashtag candidates from the analysis topics, CamelCase, deduped.

    Generic words (post, once, time, ...) make useless hashtags, so they
    are blocked even when they are frequent in the source.
    """
    tags = []
    seen = set()
    seen_stems = set()
    candidates = [w for w, _c in analysis.topics]
    if analysis.topic:
        candidates = [analysis.topic] + candidates
    for word in candidates:
        tag = re.sub(r"[^a-zA-Z0-9 ]", "", word).title().replace(" ", "")
        tag = re.sub(r"[^A-Za-z0-9]", "", tag)
        lowered = tag.lower()
        # Treat singular/plural as the same tag (#Client vs #Clients).
        stem = lowered[:-1] if lowered.endswith("s") and not lowered.endswith("ss") else lowered
        if (not tag or lowered in seen or stem in seen_stems or len(tag) < 3
                or lowered in HASHTAG_BLOCKLIST):
            continue
        seen.add(lowered)
        seen_stems.add(stem)
        tags.append("#" + tag)
        if len(tags) >= limit:
            break
    return tags


HASHTAG_BLOCKLIST = {
    "once", "twice", "really", "thing", "things", "way", "ways",
    "time", "times", "day", "days", "week", "weeks", "month", "months",
    "year", "years", "lot", "lots", "bit", "part", "side", "end",
    "start", "around", "along", "across", "first", "second", "third",
    "last", "next", "new", "good", "great", "best", "better", "bad",
    "big", "small", "much", "many", "more", "most", "some", "any",
    "all", "every", "each", "other", "another", "own", "same", "post",
    "posts", "video", "videos", "article", "blog", "page", "site",
    "just", "also", "still", "even", "back", "well", "now", "today",
    "here", "there", "how", "what", "why", "who", "which", "where",
}


def _shorten(sentence: str, max_chars: int) -> str:
    """Trim a sentence to a character budget, ending on a word boundary."""
    sentence = sentence.strip()
    if len(sentence) <= max_chars:
        return sentence
    cut = sentence[: max_chars - 1].rsplit(" ", 1)[0]
    return cut.rstrip(",;:") + "..."


def _bullet_points(analysis: Analysis, count: int = 3,
                    skip_first: bool = False) -> list:
    """Key points as short, readable lines (no trailing period needed).

    ``skip_first=True`` drops the first key point, for formatters that
    already use it as the intro paragraph -- otherwise the same sentence
    would appear twice in the output.
    """
    points = analysis.key_points[1:] if skip_first else analysis.key_points
    out = []
    for point in points[:count]:
        out.append(_shorten(point, 140).rstrip("."))
    return out


def _cta_line(analysis: Analysis) -> str:
    if analysis.cta_candidates:
        return analysis.cta_candidates[0]
    return f"Follow for more on {analysis.topic.lower()}."


def linkedin_post(analysis: Analysis, hook_style: str = "question") -> dict:
    """A LinkedIn post: hook, short lines, 3 points, question, hashtags."""
    hook = generate_hook(analysis, hook_style)
    points = _bullet_points(analysis, 4, skip_first=True)
    body_lines = [hook, ""]
    if analysis.key_points:
        body_lines.append(_shorten(analysis.key_points[0], 200))
        body_lines.append("")
    for point in points:
        body_lines.append(f"→ {point}")
    if analysis.quotes:
        body_lines.append("")
        body_lines.append(f"\"{analysis.quotes[0]}\"")
    body_lines.append("")
    question = f"What's your experience with {analysis.topic.lower()}?"
    body_lines.append(question)
    body_lines.append("")
    tags = hashtags_for(analysis, LINKEDIN_MAX_HASHTAGS)
    body_lines.append(" ".join(tags))
    text = "\n".join(body_lines).strip()
    return {
        "platform": "linkedin",
        "text": text,
        "hook": hook,
        "hashtags": tags,
        "word_count": len(text.split()),
        "char_count": len(text),
    }


def _split_tweet(text: str, prefix: str, max_chars: int = X_TWEET_MAX) -> list:
    """Split text into tweet-sized chunks, each prefixed (e.g. '2/6 ')."""
    words = text.split()
    tweets = []
    current = prefix
    for word in words:
        candidate = f"{current} {word}".strip() if current != prefix else f"{prefix}{word}"
        if len(candidate) > max_chars:
            tweets.append(current.strip())
            current = f"{prefix}{word}"
        else:
            current = candidate
    if current.strip() and current.strip() != prefix.strip():
        tweets.append(current.strip())
    return tweets


def x_thread(analysis: Analysis, hook_style: str = "question") -> dict:
    """An X/Twitter thread: hook tweet, one tweet per point, CTA tweet."""
    hook = generate_hook(analysis, hook_style)
    points = _bullet_points(analysis, 4)
    total = 2 + len(points)  # hook + points + CTA
    tweets = [f"1/{total} {hook}"]
    for i, point in enumerate(points, start=2):
        tweets.append(f"{i}/{total} {point}")
    cta = _cta_line(analysis)
    # The default CTA already says "Follow for more..." -- don't repeat it.
    if cta.lower().startswith("follow for more"):
        final_cta = cta
    else:
        final_cta = f"{cta} Follow for more on {analysis.topic.lower()}."
    tweets.append(f"{total}/{total} {final_cta}")
    # Safety net: no tweet may exceed the limit.
    safe = []
    for tweet in tweets:
        safe.append(_shorten(tweet, X_TWEET_MAX) if len(tweet) > X_TWEET_MAX else tweet)
    text = "\n\n".join(safe)
    return {
        "platform": "x_thread",
        "text": text,
        "tweets": safe,
        "tweet_count": len(safe),
        "hook": hook,
        "char_count": len(text),
    }


def instagram_caption(analysis: Analysis, hook_style: str = "bold_claim") -> dict:
    """An Instagram/Facebook-style caption: hook, body, hashtags."""
    hook = generate_hook(analysis, hook_style)
    points = _bullet_points(analysis, 3, skip_first=True)
    lines = [hook, ""]
    if analysis.key_points:
        lines.append(_shorten(analysis.key_points[0], 220))
        lines.append("")
    for point in points:
        lines.append(f"✓ {point}")
    lines.append("")
    lines.append(f"Save this for later — and share it with someone who needs it.")
    lines.append("")
    tags = hashtags_for(analysis, INSTAGRAM_MAX_HASHTAGS)
    lines.append(" ".join(tags))
    text = "\n".join(lines).strip()
    return {
        "platform": "instagram",
        "text": text,
        "hook": hook,
        "hashtags": tags,
        "char_count": len(text),
    }


def facebook_post(analysis: Analysis, hook_style: str = "story") -> dict:
    """A short conversational Facebook post ending with a question."""
    hook = generate_hook(analysis, hook_style)
    points = _bullet_points(analysis, 2)
    lines = [hook, ""]
    for point in points:
        lines.append(f"• {point}")
    lines.append("")
    lines.append(
        f"Have you tried this with {analysis.topic.lower()}? "
        "Tell me in the comments 👇"
    )
    text = "\n".join(lines).strip()
    return {
        "platform": "facebook",
        "text": text,
        "hook": hook,
        "char_count": len(text),
    }


def newsletter_section(analysis: Analysis, hook_style: str = "number") -> dict:
    """A newsletter section: 3 subject lines + intro + points + CTA."""
    hook = generate_hook(analysis, hook_style)
    topic = analysis.topic
    subject_lines = [
        f"{hook}",
        f"{topic}: what actually works (and what doesn't)",
        f"The {topic.lower()} playbook — in 2 minutes",
    ]
    points = _bullet_points(analysis, 3, skip_first=True)
    lines = [hook, ""]
    if analysis.key_points:
        lines.append(_shorten(analysis.key_points[0], 300))
        lines.append("")
    lines.append("Here's the short version:")
    lines.append("")
    for point in points:
        lines.append(f"- {point}")
    lines.append("")
    if analysis.stats:
        lines.append(
            f"Worth remembering: {analysis.stats[0].context}"
        )
        lines.append("")
    lines.append(_cta_line(analysis))
    text = "\n".join(lines).strip()
    return {
        "platform": "newsletter",
        "text": text,
        "subject_lines": subject_lines,
        "hook": hook,
        "word_count": len(text.split()),
    }


def video_script(analysis: Analysis, hook_style: str = "question") -> dict:
    """A 3-5 minute video script: titles, 15s hook, 3 beats, outro."""
    hook = generate_hook(analysis, hook_style)
    topic = analysis.topic
    titles = [
        f"{topic} — What Actually Works",
        f"How to Master {topic} (Step by Step)",
        f"The Truth About {topic} Nobody Tells You",
    ]
    points = _bullet_points(analysis, 3)
    beats = []
    for i, point in enumerate(points, start=1):
        beats.append({
            "beat": i,
            "title": f"Point {i}",
            "script": point,
            "duration_seconds": 60,
        })
    lines = [
        f"TITLE OPTIONS: {' | '.join(titles)}",
        "",
        f"HOOK (first 15 seconds): {hook}",
        "",
    ]
    for beat in beats:
        lines.append(f"BEAT {beat['beat']} (~60s): {beat['script']}")
    lines.append("")
    lines.append(f"OUTRO: {_cta_line(analysis)}")
    if analysis.quotes:
        lines.append("")
        lines.append(f"QUOTABLE LINE: \"{analysis.quotes[0]}\"")
    text = "\n".join(lines).strip()
    return {
        "platform": "video_script",
        "text": text,
        "titles": titles,
        "hook": hook,
        "beats": beats,
        "estimated_seconds": 15 + 60 * len(beats) + 15,
    }


def short_video_script(analysis: Analysis, seconds: int = 60,
                        hook_style: str = "bold_claim") -> dict:
    """A 30s or 60s vertical short: timed beats + on-screen text."""
    if seconds not in (30, 60):
        raise ValueError("short_video supports 30 or 60 seconds only.")
    hook = generate_hook(analysis, hook_style)
    points = _bullet_points(analysis, 3 if seconds == 60 else 2)
    beat_seconds = (seconds - 10) // max(1, len(points))
    beats = []
    lines = [f"HOOK (0-3s): {hook}", ""]
    elapsed = 3
    for i, point in enumerate(points, start=1):
        beats.append({
            "beat": i,
            "on_screen_text": _shorten(point, 60),
            "script": point,
            "start_seconds": elapsed,
            "duration_seconds": beat_seconds,
        })
        lines.append(
            f"BEAT {i} ({elapsed}-{elapsed + beat_seconds}s): {point}"
        )
        lines.append(f"   On-screen text: \"{_shorten(point, 60)}\"")
        elapsed += beat_seconds
    lines.append("")
    lines.append(f"CTA (last 5s): {_cta_line(analysis)}")
    text = "\n".join(lines).strip()
    return {
        "platform": "short_video",
        "text": text,
        "hook": hook,
        "beats": beats,
        "seconds": seconds,
    }


PLATFORMS = {
    "linkedin": linkedin_post,
    "x_thread": x_thread,
    "instagram": instagram_caption,
    "facebook": facebook_post,
    "newsletter": newsletter_section,
    "video_script": video_script,
    "short_video": short_video_script,
}

PLATFORM_LABELS = {
    "linkedin": "LinkedIn post",
    "x_thread": "X / Twitter thread",
    "instagram": "Instagram caption",
    "facebook": "Facebook post",
    "newsletter": "Newsletter section",
    "video_script": "YouTube video script (3-5 min)",
    "short_video": "Short video script (30s / 60s)",
}


def repurpose(analysis: Analysis, platform: str,
              hook_style: str = "question", **kwargs) -> dict:
    """Repurpose one analysis for one platform.

    Raises ValueError for an unknown platform.
    """
    if platform not in PLATFORMS:
        raise ValueError(
            f"Unknown platform '{platform}'. Choose from: "
            + ", ".join(sorted(PLATFORMS))
        )
    formatter = PLATFORMS[platform]
    if platform == "short_video":
        return formatter(analysis, kwargs.get("seconds", 60),
                         hook_style=hook_style)
    return formatter(analysis, hook_style=hook_style)


def repurpose_all(analysis: Analysis, hook_style: str = "question") -> dict:
    """Repurpose one analysis for every supported platform."""
    return {
        name: repurpose(analysis, name, hook_style=hook_style)
        for name in PLATFORMS
    }
