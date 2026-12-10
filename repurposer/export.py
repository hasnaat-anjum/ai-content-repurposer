"""Export: turn a saved session into files a user can copy and post.

``export_session`` writes one Markdown file per platform, a summary file,
and a single self-contained HTML report (inline CSS, no dependencies)
that can be opened in any browser and printed. Nothing here needs the
network.
"""

from __future__ import annotations

import html
import os

from .platforms import PLATFORM_LABELS


def _safe_filename(name: str) -> str:
    return "".join(c if c.isalnum() or c in ("-", "_") else "_"
                   for c in name).strip("_") or "output"


def export_session(session: dict, out_dir: str) -> list:
    """Write a session's outputs to ``out_dir``. Returns written paths."""
    os.makedirs(out_dir, exist_ok=True)
    outputs = session.get("outputs", {})
    scores = session.get("scores", {})
    written = []

    for platform, output in outputs.items():
        filename = f"{platform}.md"
        path = os.path.join(out_dir, filename)
        label = PLATFORM_LABELS.get(platform, platform)
        score = scores.get(platform)
        header = [f"# {label}", ""]
        if score is not None:
            header.append(f"Platform-fit score: **{score}/100**")
            header.append("")
        header.append(output.get("text", ""))
        header.append("")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(header))
        written.append(path)

    summary_path = os.path.join(out_dir, "summary.md")
    lines = [
        f"# Repurpose summary — {session.get('source_title', 'Untitled')}",
        "",
        f"- Topic: {session.get('topic', '')}",
        f"- Source words: {session.get('word_count', 0)}",
        f"- Hook style: {session.get('hook_style', '')}",
        f"- Platforms: {', '.join(session.get('platforms', []))}",
        f"- Created: {session.get('created_at', '')}",
        "",
        "## Scores",
        "",
    ]
    for platform in session.get("platforms", []):
        lines.append(f"- {PLATFORM_LABELS.get(platform, platform)}: "
                     f"{scores.get(platform, '—')}/100")
    lines.append("")
    with open(summary_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    written.append(summary_path)

    report_path = os.path.join(out_dir, "report.html")
    with open(report_path, "w", encoding="utf-8") as handle:
        handle.write(render_html_report(session))
    written.append(report_path)
    return written


def render_html_report(session: dict) -> str:
    """One self-contained HTML page for a session (inline CSS only)."""
    outputs = session.get("outputs", {})
    scores = session.get("scores", {})
    title = html.escape(session.get("source_title", "Untitled"))
    topic = html.escape(session.get("topic", ""))
    blocks = []
    for platform, output in outputs.items():
        label = html.escape(PLATFORM_LABELS.get(platform, platform))
        score = scores.get(platform, "—")
        text = html.escape(output.get("text", ""))
        blocks.append(
            f"<section><h2>{label} "
            f"<span class='score'>{score}/100</span></h2>"
            f"<pre>{text}</pre></section>"
        )
    body = "\n".join(blocks) if blocks else "<p>No outputs saved.</p>"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Repurpose report — {title}</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 760px;
         margin: 2rem auto; padding: 0 1rem; color: #1a1a1a; }}
  h1 {{ font-size: 1.5rem; }} h2 {{ font-size: 1.15rem; margin-top: 2rem; }}
  .score {{ background: #0a1931; color: #ffc400; padding: 0.1rem 0.5rem;
           border-radius: 999px; font-size: 0.85rem; }}
  pre {{ white-space: pre-wrap; background: #f4f4f4; padding: 1rem;
        border-radius: 8px; font-size: 0.95rem; line-height: 1.5; }}
  .meta {{ color: #555; }}
</style>
</head>
<body>
<h1>Repurpose report — {title}</h1>
<p class="meta">Topic: {topic} · Source words: {session.get('word_count', 0)} ·
Hook style: {html.escape(str(session.get('hook_style', '')))} ·
Created: {html.escape(str(session.get('created_at', '')))}</p>
{body}
</body>
</html>
"""
