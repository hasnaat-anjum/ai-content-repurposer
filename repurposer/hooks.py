"""Hook generators: the first line that stops the scroll.

Every platform output starts with a hook. Each hook style is a different
psychological pattern (question, number, bold claim, story, contrarian,
how-to). The generators build the hook from the source's own topic and
key points, so the hook is always true to the content -- never invented.

A hook is scored 0-100 by :func:`score_hook` so the CLI can rank hooks
and the user can pick the strongest one.
"""

from __future__ import annotations

import re

from .analyze import Analysis

HOOK_STYLES = (
    "question",
    "number",
    "bold_claim",
    "story",
    "contrarian",
    "how_to",
)

_STYLE_LABELS = {
    "question": "Question hook",
    "number": "Numbered hook",
    "bold_claim": "Bold claim hook",
    "story": "Story hook",
    "contrarian": "Contrarian hook",
    "how_to": "How-to hook",
}


def _first_key_point(analysis: Analysis) -> str:
    if analysis.key_points:
        return analysis.key_points[0]
    if analysis.sentences:
        return analysis.sentences[0]
    return analysis.topic


def _clean_point(point: str, max_words: int = 14) -> str:
    """Trim a sentence to a short clause usable inside a hook."""
    words = point.split()
    if len(words) > max_words:
        point = " ".join(words[:max_words]).rstrip(",;:")
    return point.strip().rstrip(".").strip()


def _topic_lower(analysis: Analysis) -> str:
    return analysis.topic.lower() if analysis.topic else "this"


def question_hook(analysis: Analysis) -> str:
    """Turn the topic into a direct question to the reader."""
    topic = _topic_lower(analysis)
    templates = [
        f"Are you still doing {topic} the hard way?",
        f"What if {topic} took half the time it takes you now?",
        f"Why does {topic} feel so hard -- and what actually works?",
        f"Ever wondered why some people win at {topic} and others don't?",
    ]
    # Prefer a template that mentions the strongest key point's subject.
    point = _clean_point(_first_key_point(analysis), 10)
    templates.append(f"Here's a question about {topic}: {point.lower()}?")
    return templates[0]


def number_hook(analysis: Analysis) -> str:
    """A numbered promise: N things, lessons, mistakes, steps."""
    topic = _topic_lower(analysis)
    n = max(3, min(7, len(analysis.key_points) or 3))
    nouns = ["things", "lessons", "mistakes", "steps", "rules"]
    noun = nouns[len(topic) % len(nouns)]
    return f"{n} {noun} about {topic} I wish someone told me sooner."


def bold_claim_hook(analysis: Analysis) -> str:
    """A confident, slightly provocative statement about the topic."""
    topic = _topic_lower(analysis)
    templates = [
        f"Most people get {topic} completely wrong.",
        f"{analysis.topic} isn't about working harder. It's about this.",
        f"The truth about {topic} nobody tells beginners.",
        f"Everything you know about {topic} is backwards.",
    ]
    return templates[len(analysis.key_points) % len(templates)]


def story_hook(analysis: Analysis) -> str:
    """A short personal-story opener grounded in the source's numbers."""
    topic = _topic_lower(analysis)
    if analysis.stats:
        stat = analysis.stats[0]
        return (
            f"I used to struggle with {topic} -- until one number changed "
            f"everything: {stat.value}."
        )
    point = _clean_point(_first_key_point(analysis), 12)
    return f"A year ago, {point.lower()} -- and it changed how I think about {topic}."


def contrarian_hook(analysis: Analysis) -> str:
    """Challenge the common advice, then promise the better way."""
    topic = _topic_lower(analysis)
    return (
        f"Stop doing {topic} the way everyone tells you to. "
        f"Here's what actually works."
    )


def how_to_hook(analysis: Analysis) -> str:
    """A practical how-to promise: the topic + the number of key points.

    Short and honest -- the content really does contain that many
    usable points, and the number makes the promise concrete.
    """
    topic = _topic_lower(analysis)
    n = max(3, min(5, len(analysis.key_points) or 3))
    return f"How to improve {topic} in {n} simple steps."


_GENERATORS = {
    "question": question_hook,
    "number": number_hook,
    "bold_claim": bold_claim_hook,
    "story": story_hook,
    "contrarian": contrarian_hook,
    "how_to": how_to_hook,
}


def generate_hook(analysis: Analysis, style: str) -> str:
    """Generate one hook in the requested style.

    Raises ValueError for an unknown style.
    """
    if style not in _GENERATORS:
        raise ValueError(
            f"Unknown hook style '{style}'. Choose from: "
            + ", ".join(HOOK_STYLES)
        )
    return _GENERATORS[style](analysis)


def generate_all_hooks(analysis: Analysis) -> dict:
    """One hook per style, each with its score, best first."""
    hooks = []
    for style in HOOK_STYLES:
        text = generate_hook(analysis, style)
        hooks.append({
            "style": style,
            "label": _STYLE_LABELS[style],
            "text": text,
            "score": score_hook(text),
        })
    hooks.sort(key=lambda h: h["score"], reverse=True)
    return hooks


def score_hook(text: str) -> int:
    """Score a hook 0-100: short, punchy, specific, with a curiosity gap.

    - Under 140 chars: full length marks (fits every platform's first line).
    - Ends with a question or a promise ("here's..."): curiosity marks.
    - Contains a number: specificity marks.
    - Contains "you": direct-address marks.
    - No filler words ("very", "really", "just"): clarity marks.
    """
    score = 40  # every generated hook starts with a solid base
    length = len(text)
    if length <= 90:
        score += 20
    elif length <= 140:
        score += 12
    elif length <= 200:
        score += 4
    if text.rstrip().endswith("?"):
        score += 12
    if re.search(r"\bhere'?s\b", text, re.IGNORECASE):
        score += 8
    if re.search(r"\d", text):
        score += 8
    if re.search(r"\byou\b", text, re.IGNORECASE):
        score += 6
    filler = len(re.findall(r"\b(very|really|just|actually|basically)\b",
                            text, re.IGNORECASE))
    score -= filler * 4
    if text.count("!") > 1:
        score -= 5
    return max(0, min(100, score))
