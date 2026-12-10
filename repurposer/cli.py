"""Command-line interface for AI Content Repurposer.

Usage examples (run from the project root)::

    python -m repurposer analyze examples/sample-blog-post.md
    python -m repurposer hooks examples/sample-blog-post.md
    python -m repurposer repurpose examples/sample-blog-post.md \\
        --platforms linkedin,x_thread,instagram
    python -m repurposer repurpose examples/sample-blog-post.md --all
    python -m repurposer batch examples/ --platforms linkedin,newsletter
    python -m repurposer history
    python -m repurposer stats
    python -m repurposer export <session-id> --out out/my-post
    python -m repurposer demo

Input can be a file path or ``-`` (read from stdin), so the tool composes
with pipes: ``pbpaste | python -m repurposer repurpose - --all``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from .analyze import analyze_text
from .export import export_session
from .hooks import HOOK_STYLES, generate_all_hooks, generate_hook
from .platforms import PLATFORM_LABELS, PLATFORMS, repurpose, repurpose_all
from .scoring import grade_for, score_output
from .store import (
    DEFAULT_DATA_FILE,
    add_session,
    compute_stats,
    get_session,
    list_sessions,
    load_store,
    save_store,
)


def _read_source(path: str) -> str:
    """Read source text from a file, stdin ('-'), or fail clearly."""
    if path == "-":
        return sys.stdin.read()
    if not os.path.exists(path):
        raise FileNotFoundError(f"Source file not found: {path}")
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _parse_platforms(value: str) -> list:
    """Parse a comma list of platform names, validating each one."""
    platforms = [p.strip() for p in value.split(",") if p.strip()]
    unknown = [p for p in platforms if p not in PLATFORMS]
    if unknown:
        raise ValueError(
            "Unknown platform(s): " + ", ".join(unknown)
            + ". Choose from: " + ", ".join(sorted(PLATFORMS))
        )
    seen = []
    for platform in platforms:
        if platform not in seen:
            seen.append(platform)
    return seen


def _print_analysis(analysis, as_json: bool) -> None:
    if as_json:
        print(json.dumps(analysis.as_dict(), indent=2, ensure_ascii=False))
        return
    print(f"Title:        {analysis.title}")
    print(f"Topic:        {analysis.topic}")
    print(f"Words:        {analysis.word_count} "
          f"({analysis.reading_minutes:.1f} min read)")
    print(f"Sentences:    {analysis.sentence_count}  "
          f"Paragraphs: {analysis.paragraph_count}")
    print(f"Readability:  {analysis.reading_level} "
          f"(Flesch {analysis.flesch_ease:.0f}/100)")
    print(f"Tone:         {analysis.tone}")
    print("Top topics:   " + ", ".join(
        f"{w} ({c})" for w, c in analysis.topics[:5]))
    print()
    print("Key points:")
    for point in analysis.key_points:
        print(f"  - {point}")
    if analysis.quotes:
        print()
        print("Quotable lines:")
        for quote in analysis.quotes:
            print(f'  "{quote}"')
    if analysis.stats:
        print()
        print("Numbers found:")
        for stat in analysis.stats[:5]:
            print(f"  - {stat.value}  ({stat.context[:80]}...)")
    if analysis.cta_candidates:
        print()
        print("Possible calls to action:")
        for cta in analysis.cta_candidates:
            print(f"  - {cta}")


def _print_output(platform: str, output: dict, score: dict) -> None:
    label = PLATFORM_LABELS.get(platform, platform)
    print("=" * 72)
    print(f"{label}  —  {score['score']}/100 ({score['grade']})")
    print("=" * 72)
    print(output["text"])
    print()
    if score["suggestions"]:
        print("Suggestions:")
        for suggestion in score["suggestions"]:
            print(f"  - {suggestion}")
    print()


def _run_repurpose(analysis, platforms: list, hook_style: str,
                   store_path: str, source_file: str,
                   out_dir: str | None) -> dict:
    """Repurpose for the given platforms, score, save, optionally export."""
    outputs = {}
    scores = {}
    for platform in platforms:
        output = repurpose(analysis, platform, hook_style=hook_style)
        scored = score_output(platform, output)
        outputs[platform] = output
        scores[platform] = scored["score"]
        _print_output(platform, output, scored)

    store = load_store(store_path)
    session = add_session(
        store,
        source_title=analysis.title or analysis.topic or "Untitled",
        topic=analysis.topic,
        word_count=analysis.word_count,
        platforms=platforms,
        hook_style=hook_style,
        scores=scores,
        source_file=source_file,
    )
    # Keep the full outputs inside the session so `export` works later
    # without re-running the analysis.
    session["outputs"] = outputs
    save_store(store_path, store)
    print(f"Saved as session {session['id']} "
          f"(data file: {store_path}).")

    if out_dir:
        written = export_session(session, out_dir)
        print(f"Exported {len(written)} file(s) to {out_dir}/")
    return session


def cmd_analyze(args) -> int:
    try:
        text = _read_source(args.source)
        analysis = analyze_text(text)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    _print_analysis(analysis, args.json)
    return 0


def cmd_hooks(args) -> int:
    try:
        text = _read_source(args.source)
        analysis = analyze_text(text)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if args.style:
        try:
            hook = generate_hook(analysis, args.style)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(hook)
        return 0
    for hook in generate_all_hooks(analysis):
        print(f"[{hook['score']:>3}/100] {hook['label']}: {hook['text']}")
    return 0


def cmd_repurpose(args) -> int:
    try:
        text = _read_source(args.source)
        analysis = analyze_text(text)
        if args.all:
            platforms = list(PLATFORMS)
        elif args.platforms:
            platforms = _parse_platforms(args.platforms)
        else:
            platforms = ["linkedin", "x_thread", "instagram"]
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    _run_repurpose(analysis, platforms, args.hook, args.data,
                   args.source if args.source != "-" else "",
                   args.out)
    return 0


def cmd_batch(args) -> int:
    """Repurpose every .md/.txt file in a folder, one session each."""
    if not os.path.isdir(args.folder):
        print(f"Error: folder not found: {args.folder}", file=sys.stderr)
        return 1
    try:
        platforms = (_parse_platforms(args.platforms) if args.platforms
                     else ["linkedin", "x_thread", "instagram"])
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    files = sorted(
        f for f in os.listdir(args.folder)
        if f.lower().endswith((".md", ".txt"))
    )
    if not files:
        print(f"No .md/.txt files in {args.folder}.")
        return 1
    done, failed = 0, 0
    for filename in files:
        path = os.path.join(args.folder, filename)
        print(f"\n### {filename}")
        try:
            analysis = analyze_text(_read_source(path))
        except ValueError as exc:
            print(f"Skipped: {exc}")
            failed += 1
            continue
        out_dir = None
        if args.out:
            out_dir = os.path.join(
                args.out, os.path.splitext(filename)[0])
        _run_repurpose(analysis, platforms, args.hook, args.data,
                       path, out_dir)
        done += 1
    print(f"\nBatch done: {done} repurposed, {failed} skipped.")
    return 0 if failed == 0 else 1


def cmd_history(args) -> int:
    store = load_store(args.data)
    sessions = list_sessions(store, args.limit)
    if not sessions:
        print("No sessions yet. Run `repurpose` first.")
        return 0
    for session in sessions:
        scores = ", ".join(
            f"{p}:{session['scores'].get(p, '—')}"
            for p in session["platforms"])
        print(f"{session['id']}  {session['created_at'][:10]}  "
              f"{session['source_title'][:50]}")
        print(f"    topic: {session['topic']} | "
              f"platforms: {', '.join(session['platforms'])} | "
              f"scores: {scores}")
    return 0


def cmd_stats(args) -> int:
    store = load_store(args.data)
    stats = compute_stats(store)
    print(f"Total sessions:       {stats['total_sessions']}")
    print(f"Total outputs:        {stats['total_outputs']}")
    print(f"Total source words:   {stats['total_source_words']}")
    if stats["overall_average_score"] is not None:
        print(f"Overall avg score:    {stats['overall_average_score']}/100")
    if stats["best_platform"]:
        print(f"Best-scoring platform: {stats['best_platform']} "
              f"({stats['average_score_by_platform'][stats['best_platform']]}/100)")
    print()
    print("Outputs per platform:")
    for platform, count in sorted(stats["platform_counts"].items(),
                                  key=lambda item: -item[1]):
        avg = stats["average_score_by_platform"].get(platform, "—")
        print(f"  {platform:<15} {count:>3}  (avg score {avg})")
    return 0


def cmd_export(args) -> int:
    store = load_store(args.data)
    session = get_session(store, args.session_id)
    if session is None:
        print(f"Error: no session with id '{args.session_id}'. "
              "Run `history` to list sessions.", file=sys.stderr)
        return 1
    if not session.get("outputs"):
        print("Error: this session has no saved outputs to export.",
              file=sys.stderr)
        return 1
    written = export_session(session, args.out)
    print(f"Exported {len(written)} file(s) to {args.out}/")
    for path in written:
        print(f"  {path}")
    return 0


def cmd_demo(args) -> int:
    """Run the built-in example end to end (no file needed)."""
    here = os.path.dirname(os.path.abspath(__file__))
    example = os.path.join(here, "..", "examples", "sample-blog-post.md")
    if not os.path.exists(example):
        print("Error: demo example file is missing.", file=sys.stderr)
        return 1
    print("Demo: repurposing examples/sample-blog-post.md for all platforms.\n")
    analysis = analyze_text(_read_source(example))
    _print_analysis(analysis, as_json=False)
    print()
    _run_repurpose(analysis, list(PLATFORMS), "question", args.data,
                   example, None)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repurposer",
        description="Turn one piece of content into native posts for "
                    "every platform. Free, local, no API key.",
    )
    parser.add_argument("--data", default=DEFAULT_DATA_FILE,
                        help="path to the sessions data file "
                             f"(default: {DEFAULT_DATA_FILE})")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("analyze", help="analyze one source text")
    p.add_argument("source", help="file path, or - for stdin")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_analyze)

    p = sub.add_parser("hooks", help="generate hook options for a source")
    p.add_argument("source", help="file path, or - for stdin")
    p.add_argument("--style", choices=list(HOOK_STYLES),
                   help="generate only this hook style")
    p.set_defaults(func=cmd_hooks)

    p = sub.add_parser("repurpose", help="repurpose one source")
    p.add_argument("source", help="file path, or - for stdin")
    p.add_argument("--platforms",
                   help="comma list: " + ", ".join(sorted(PLATFORMS)))
    p.add_argument("--all", action="store_true",
                   help="repurpose for every platform")
    p.add_argument("--hook", default="question", choices=list(HOOK_STYLES),
                   help="hook style (default: question)")
    p.add_argument("--out", help="also export files to this folder")
    p.set_defaults(func=cmd_repurpose)

    p = sub.add_parser("batch", help="repurpose every file in a folder")
    p.add_argument("folder", help="folder of .md/.txt source files")
    p.add_argument("--platforms",
                   help="comma list: " + ", ".join(sorted(PLATFORMS)))
    p.add_argument("--hook", default="question", choices=list(HOOK_STYLES))
    p.add_argument("--out", help="export each file's outputs under here")
    p.set_defaults(func=cmd_batch)

    p = sub.add_parser("history", help="list past repurpose sessions")
    p.add_argument("--limit", type=int, default=10)
    p.set_defaults(func=cmd_history)

    p = sub.add_parser("stats", help="totals and average scores")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("export", help="export a saved session to files")
    p.add_argument("session_id", help="session id from `history`")
    p.add_argument("--out", required=True, help="folder to write files to")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("demo", help="run the built-in example end to end")
    p.set_defaults(func=cmd_demo)
    return parser


def main(argv: list | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
