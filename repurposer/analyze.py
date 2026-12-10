"""Text analysis engine for AI Content Repurposer.

Takes one piece of source content (a blog post, transcript, long social
post, video script, ...) and pulls out everything the platform formatters
need: the main topic, the key points, quotable lines, numbers/stats, the
tone, and readability figures.

Everything here is pure Python standard library -- no API key, no model
download, no network. The "AI" is a set of deterministic, explainable
heuristics: word-frequency topic extraction, sentence scoring for key
points, and word-list tone detection. That keeps the tool free, private
and instant, and every result can be traced back to the source text.
"""

from __future__ import annotations

import math
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field

# Words that carry no topical meaning on their own. Filtered out before
# topic extraction so "the", "and", "you" never become a "topic".
STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "when",
    "while", "as", "at", "by", "for", "from", "in", "into", "of", "on",
    "to", "with", "without", "about", "above", "after", "before",
    "between", "through", "under", "over", "up", "down", "out", "off",
    "i", "me", "my", "we", "our", "you", "your", "he", "she", "it",
    "its", "they", "them", "their", "this", "that", "these", "those",
    "is", "am", "are", "was", "were", "be", "been", "being", "have",
    "has", "had", "do", "does", "did", "will", "would", "can", "could",
    "should", "may", "might", "must", "shall", "not", "no", "yes",
    "so", "very", "just", "also", "more", "most", "much", "many",
    "some", "any", "all", "each", "every", "both", "few", "other",
    "another", "one", "two", "three", "first", "second", "new", "get",
    "got", "make", "made", "take", "use", "used", "using", "way",
    "ways", "thing", "things", "people", "really", "actually", "even",
    "still", "back", "well", "now", "today", "here", "there", "how",
    "what", "why", "who", "which", "where", "than", "then", "them",
    "us", "him", "her", "his", "hers", "ours", "yours", "am", "an",
    "let", "lets", "like", "know", "think", "want", "need", "look",
    "see", "say", "said", "says", "go", "going", "went", "come",
    "came", "keep", "keeps", "put", "set", "try", "tried", "help",
    "helps", "work", "works", "worked", "working", "time", "times",
    "day", "days", "week", "weeks", "month", "months", "year",
    "years", "right", "good", "great", "best", "better", "bad",
    "big", "small", "lot", "lots", "bit", "kind", "sort", "point",
    "part", "side", "end", "start", "around", "along", "across",
    "per", "via", "etc", "eg", "ie", "im", "ive", "dont", "cant",
    "wont", "isnt", "arent", "wasnt", "didnt", "doesnt", "couldnt",
    "shouldnt", "wouldnt", "thats", "theres", "heres", "whats",
    # Generic verbs that carry no topical meaning.
    "wants", "give", "gives", "gets", "comes", "takes", "find",
    "found", "becomes", "become", "seems", "feels", "leaves",
    "brings", "shows", "means", "tells", "asks", "turns",
    # Generic adjectives/determiners that carry no topical meaning.
    "same", "different", "own", "last", "next", "main", "key", "top",
    "simple", "easy", "hard", "common", "general", "specific",
    "particular", "full", "whole", "entire", "long", "short", "high",
    "low", "available", "possible", "important", "sure", "free",
}

# Marker words used for the (simple, transparent) tone detector.
TONE_MARKERS = {
    "motivational": {
        "achieve", "success", "dream", "believe", "possible", "unstoppable",
        "growth", "mindset", "journey", "inspire", "inspired", "win",
        "winning", "goals", "ambition", "hustle", "grind", "never give up",
        "keep going", "you can", "you got this", "breakthrough",
    },
    "instructional": {
        "step", "steps", "first", "second", "third", "how to", "guide",
        "tutorial", "learn", "follow", "start by", "make sure",
        "remember to", "tip", "tips", "trick", "tricks", "method",
        "process", "checklist", "template",
    },
    "conversational": {
        "hey", "honestly", "look", "listen", "real talk", "here's the thing",
        "let me", "i mean", "you know", "by the way", "quick story",
        "funny enough", "turns out", "guess what",
    },
    "formal": {
        "therefore", "furthermore", "moreover", "consequently", "in addition",
        "accordingly", "notwithstanding", "furthermore", "henceforth",
        "utilize", "implement", "facilitate", "leverage", "paradigm",
        "stakeholders", "methodology", "comprehensive",
    },
    "urgent": {
        "now", "today", "limited", "hurry", "before it's gone", "last chance",
        "don't miss", "act fast", "deadline", "expires", "only",
        "running out", "almost gone",
    },
}

# Imperative verbs that usually start a call to action.
CTA_VERBS = {
    "download", "grab", "get", "try", "start", "join", "sign", "book",
    "claim", "check", "read", "watch", "listen", "follow", "subscribe",
    "share", "comment", "click", "visit", "learn", "discover", "dm",
    "message", "reply", "apply", "enroll", "register", "buy", "shop",
    "order", "save", "send", "tell", "ask", "drop",
}

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")
_WORD = re.compile(r"[a-zA-Z][a-zA-Z'\-]*")
_NUMBER = re.compile(
    r"(?<!\w)(?:\$|£|€)?\d[\d,]*(?:\.\d+)?\s*(?:%|percent|k|m|million|billion)?"
    r"(?:\s*(?:per\s+\w+|a\s+\w+|/ ?\w+))?(?![a-zA-Z])",
    re.IGNORECASE,
)
_QUOTE = re.compile(r'"([^"]{15,220})"|\u201c([^"\u201d]{15,220})\u201d')


@dataclass
class Stat:
    """A number found in the source, with the sentence around it."""

    value: str
    context: str

    def as_dict(self) -> dict:
        return {"value": self.value, "context": self.context}


@dataclass
class Analysis:
    """Everything the platform formatters need about one source text."""

    title: str = ""
    topic: str = ""
    topics: list = field(default_factory=list)          # [(word, count)]
    key_points: list = field(default_factory=list)      # best sentences
    quotes: list = field(default_factory=list)          # quotable lines
    stats: list = field(default_factory=list)           # Stat objects
    tone: str = "conversational"
    tone_scores: dict = field(default_factory=dict)
    cta_candidates: list = field(default_factory=list)  # imperative sentences
    word_count: int = 0
    sentence_count: int = 0
    paragraph_count: int = 0
    reading_minutes: float = 0.0
    flesch_ease: float = 0.0
    reading_level: str = "Standard"
    sentences: list = field(default_factory=list)
    source_text: str = ""

    def as_dict(self) -> dict:
        return {
            "title": self.title,
            "topic": self.topic,
            "topics": self.topics,
            "key_points": self.key_points,
            "quotes": self.quotes,
            "stats": [s.as_dict() for s in self.stats],
            "tone": self.tone,
            "tone_scores": self.tone_scores,
            "cta_candidates": self.cta_candidates,
            "word_count": self.word_count,
            "sentence_count": self.sentence_count,
            "paragraph_count": self.paragraph_count,
            "reading_minutes": round(self.reading_minutes, 1),
            "flesch_ease": round(self.flesch_ease, 1),
            "reading_level": self.reading_level,
            "sentences": self.sentences,
        }


def split_sentences(text: str) -> list:
    """Split text into sentences, keeping abbreviations intact-ish."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    parts = _SENTENCE_SPLIT.split(text)
    out = []
    for part in parts:
        part = part.strip()
        if part:
            out.append(part)
    return out


def split_paragraphs(text: str) -> list:
    """Split on blank lines (or single newlines for pasted content)."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if len(paras) <= 1:
        # No blank lines: treat long runs separated by one newline as paras.
        paras = [p.strip() for p in text.split("\n") if p.strip()]
    return paras


def _words(text: str) -> list:
    return [w.lower() for w in _WORD.findall(text)]


def _syllables(word: str) -> int:
    """Rough syllable count: vowel groups, minus a silent trailing 'e'."""
    word = word.lower()
    word = re.sub(r"[^a-z]", "", word)
    if not word:
        return 0
    groups = len(re.findall(r"[aeiouy]+", word))
    if word.endswith("e"):
        groups -= 1
    if word.endswith("le") and len(word) > 2 and word[-3] not in "aeiouy":
        groups += 1
    return max(1, groups)


def flesch_reading_ease(text: str, sentences: list) -> float:
    """Flesch Reading Ease 0-100 (higher = easier to read)."""
    words = _words(text)
    if not words or not sentences:
        return 0.0
    syllable_total = sum(_syllables(w) for w in words)
    words_per_sentence = len(words) / len(sentences)
    syllables_per_word = syllable_total / len(words)
    score = 206.835 - 1.015 * words_per_sentence - 84.6 * syllables_per_word
    return max(0.0, min(100.0, score))


def reading_level_label(score: float) -> str:
    if score >= 90:
        return "Very Easy"
    if score >= 80:
        return "Easy"
    if score >= 70:
        return "Fairly Easy"
    if score >= 60:
        return "Standard"
    if score >= 50:
        return "Fairly Difficult"
    if score >= 30:
        return "Difficult"
    return "Very Difficult"


def extract_topics(text: str, limit: int = 8) -> list:
    """Most frequent content words (stopwords removed), best first."""
    words = [w for w in _words(text) if w not in STOPWORDS and len(w) > 2]
    counts = Counter(words)
    # Two-word phrases are often the real topic ("content marketing").
    bigrams = Counter()
    tokens = [w for w in _words(text) if w not in STOPWORDS]
    for a, b in zip(tokens, tokens[1:]):
        if len(a) > 2 and len(b) > 2:
            bigrams[f"{a} {b}"] += 1
    topics = [(w, c) for w, c in counts.most_common(limit)]
    strong_bigrams = [(p, c) for p, c in bigrams.most_common(3) if c >= 2]
    return topics, strong_bigrams


def score_sentence(sentence: str, topic_words: set) -> float:
    """Score a sentence as a key point: topical words, good length, position.

    Short punchy sentences and sentences packed with the document's own
    topic words score highest. Very long sentences score lower because
    they rarely survive as a social-media bullet.
    """
    words = _words(sentence)
    if not words:
        return 0.0
    topical = sum(1 for w in words if w in topic_words)
    density = topical / len(words)
    length = len(words)
    if length < 5:
        length_score = 0.3
    elif length <= 28:
        length_score = 1.0
    elif length <= 40:
        length_score = 0.6
    else:
        length_score = 0.25
    # Sentences with numbers or a colon usually carry a concrete point.
    bonus = 0.0
    if _NUMBER.search(sentence):
        bonus += 0.15
    if ":" in sentence:
        bonus += 0.05
    return density * 2.0 + length_score + bonus


def extract_key_points(sentences: list, topic_words: set, limit: int = 5) -> list:
    """Pick the strongest, non-duplicate sentences as the key points."""
    scored = []
    for i, sentence in enumerate(sentences):
        # First and last sentences get a small boost: intros and
        # conclusions usually state the point plainly.
        position_bonus = 0.15 if i in (0, len(sentences) - 1) else 0.0
        scored.append((score_sentence(sentence, topic_words) + position_bonus,
                       i, sentence))
    scored.sort(key=lambda item: item[0], reverse=True)
    chosen = []
    seen = set()
    for _score, _i, sentence in scored:
        # Skip near-duplicates: same first 6 words as an already chosen one.
        key = " ".join(_words(sentence)[:6])
        if key in seen:
            continue
        seen.add(key)
        chosen.append(sentence)
        if len(chosen) >= limit:
            break
    # Keep the original order so the points read like the source.
    order = {s: i for i, s in enumerate(sentences)}
    chosen.sort(key=lambda s: order.get(s, 0))
    return chosen


def extract_quotes(text: str) -> list:
    """Quoted passages (15-220 chars) -- ready-made shareable lines."""
    quotes = []
    for match in _QUOTE.finditer(text):
        quote = match.group(1) or match.group(2)
        quote = " ".join(quote.split())
        if quote and quote not in quotes:
            quotes.append(quote)
    return quotes


def extract_stats(sentences: list) -> list:
    """Numbers with their sentence, so a stat never loses its context.

    Ordered strongest first: percentages and money first (they make the
    best hooks and proof points), then by size. The sentence order is
    kept only as a tie-breaker.
    """
    stats = []
    seen = set()
    for sentence in sentences:
        for match in _NUMBER.finditer(sentence):
            value = match.group(0).strip()
            if value.lower() in seen or value in ("1", "2", "3"):
                continue
            seen.add(value.lower())
            stats.append(Stat(value=value, context=sentence.strip()))

    def _strength(stat: Stat) -> tuple:
        digits = re.sub(r"[^\d.]", "", stat.value)
        try:
            magnitude = float(digits) if digits else 0.0
        except ValueError:
            magnitude = 0.0
        weight = 0
        if "%" in stat.value or "percent" in stat.value.lower():
            weight = 3
        elif stat.value[:1] in ("$", "£", "€"):
            weight = 2
        elif magnitude >= 100:
            weight = 1
        return (weight, magnitude)

    stats.sort(key=_strength, reverse=True)
    return stats[:10]


def detect_tone(text: str) -> tuple:
    """Score each tone by marker hits; return (best tone, all scores)."""
    lowered = text.lower()
    scores = {}
    for tone, markers in TONE_MARKERS.items():
        hits = 0
        for marker in markers:
            hits += len(re.findall(r"\b" + re.escape(marker) + r"\b", lowered))
        scores[tone] = hits
    best = max(scores, key=lambda t: scores[t])
    if scores[best] == 0:
        best = "conversational"
    return best, scores


def extract_cta_candidates(sentences: list) -> list:
    """Sentences that start with (or contain early) an imperative verb."""
    out = []
    for sentence in sentences:
        words = _words(sentence)
        if not words:
            continue
        if words[0] in CTA_VERBS or (len(words) > 1 and words[1] in CTA_VERBS):
            cleaned = sentence.strip()
            if 5 <= len(words) <= 30 and cleaned not in out:
                out.append(cleaned)
    return out[:5]


def _guess_title(paragraphs: list, sentences: list) -> str:
    """First line if it looks like a heading, else the first sentence.

    Markdown headings (``# ...``) have their markers stripped first.
    """
    if not paragraphs:
        return ""
    first_line = paragraphs[0].split("\n")[0].strip()
    first_line = re.sub(r"^#{1,6}\s+", "", first_line).strip()
    if first_line and len(first_line) <= 90 and not first_line.endswith("."):
        return first_line
    title = sentences[0] if sentences else ""
    return title.rstrip(".").strip()


def _strip_markdown_headings(text: str) -> str:
    """Turn Markdown headings into plain sentences.

    A heading line like ``# How I Get Clients`` has no full stop, so a
    sentence splitter would glue it to the next sentence. Ending the
    heading with a period keeps it a sentence of its own.
    """
    lines = []
    for line in text.split("\n"):
        match = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if match:
            heading = match.group(2)
            if not heading.endswith((".", "!", "?", ":")):
                heading += "."
            lines.append(heading)
        else:
            lines.append(line)
    return "\n".join(lines)


def _topic_from_key_points(key_points: list, topic_words: set) -> str:
    """Find the main topic inside the strongest key point.

    The highest-scored key point is usually the document's thesis, so
    the first two-word phrase inside it (both words topical) is a much
    better topic than the most frequent bigram in the whole text, which
    is often a repeated aside ("job boards" in a post about content
    marketing). Falls back to "" when no such phrase exists.
    """
    for point in key_points:
        words = _words(point)
        for a, b in zip(words, words[1:]):
            if a in topic_words and b in topic_words:
                return f"{a} {b}".title()
    return ""


def analyze_text(text: str) -> Analysis:
    """Full analysis of one source text. Raises ValueError on empty input."""
    if not text or not text.strip():
        raise ValueError("Source text is empty -- nothing to analyze.")
    text = text.strip()
    # Headings become their own sentences so they never glue onto the
    # sentence after them (see _strip_markdown_headings).
    clean_text = _strip_markdown_headings(text)
    paragraphs = split_paragraphs(clean_text)
    sentences = split_sentences(clean_text)
    words = _words(clean_text)

    topics, bigrams = extract_topics(clean_text)
    topic_words = {w for w, _c in topics}
    # Bigrams count as topic words too, so "content marketing" scores.
    for phrase, _c in bigrams:
        topic_words.update(phrase.split())

    key_points = extract_key_points(sentences, topic_words)
    # The main topic comes from the strongest key point (the thesis),
    # not from the most repeated bigram in the whole text.
    main_topic = _topic_from_key_points(key_points, topic_words)
    if not main_topic:
        if bigrams:
            main_topic = bigrams[0][0]
        elif topics:
            main_topic = topics[0][0]
        main_topic = main_topic.title()

    tone, tone_scores = detect_tone(clean_text)
    ease = flesch_reading_ease(clean_text, sentences)

    return Analysis(
        title=_guess_title(paragraphs, sentences),
        topic=main_topic,
        topics=[(w, c) for w, c in topics],
        key_points=key_points,
        quotes=extract_quotes(clean_text),
        stats=extract_stats(sentences),
        tone=tone,
        tone_scores=tone_scores,
        cta_candidates=extract_cta_candidates(sentences),
        word_count=len(words),
        sentence_count=len(sentences),
        paragraph_count=len(paragraphs),
        reading_minutes=len(words) / 200.0,
        flesch_ease=ease,
        reading_level=reading_level_label(ease),
        sentences=sentences,
        source_text=text,
    )
