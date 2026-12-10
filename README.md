# AI Content Repurposer

**Write once. Post everywhere.** Turn one blog post, transcript, or long
social post into native content for LinkedIn, X, Instagram, Facebook,
your newsletter, and video scripts — in seconds, for free, on your own
computer.

## The problem it solves

Creators write one good post and then manually rewrite it five times for
five platforms — or they let it die after one post. The tools that do this
for you are paid SaaS ($20-50/month) or need an LLM API key and send your
drafts to someone else's server. There was no free, local, zero-setup
repurposer. This is that tool.

## What it does

- **Analyze** any text: topic, key points, quotable lines, numbers/stats,
  tone, and readability (Flesch score).
- **Generate 6 hook styles** — question, numbered, bold claim, story,
  contrarian, how-to — each scored 0-100 so you can pick the strongest.
- **Repurpose for 7 platforms**: LinkedIn post, X/Twitter thread,
  Instagram caption, Facebook post, newsletter section, YouTube video
  script, and 30s/60s short-video script. Every output follows that
  platform's real rules (see `docs/PLATFORMS.md`).
- **Score every output 0-100** with a grade (A-F) and concrete
  suggestions — no black box, the rules are in `docs/PLATFORMS.md`.
- **Keep history**: every run is saved (atomic JSON store with `.bak`
  backup), so you can list past sessions, see your stats, and export any
  session later as Markdown files + a self-contained HTML report.
- **Batch mode**: repurpose a whole folder of source files at once.

## Who it helps

- **Freelancers & small businesses** — one client story becomes a week's
  worth of posts without writing anything five times.
- **Marketers & creators** — a blog post or video transcript becomes a
  LinkedIn post, a thread, captions, and a newsletter section in one run.
- **Sellers** — turn a product story into posts for every channel where
  buyers spend time.

## Quick start

No dependencies — Python 3.10+ only, standard library.

```bash
git clone https://github.com/hasnaat-anjum/ai-content-repurposer.git
cd ai-content-repurposer

# See it work on the built-in example (all 7 platforms)
python3 -m repurposer demo

# Analyze your own text
python3 -m repurposer analyze examples/sample-blog-post.md

# Get 6 hook options, best first
python3 -m repurposer hooks examples/sample-blog-post.md

# Repurpose for LinkedIn, X and Instagram
python3 -m repurposer repurpose examples/sample-blog-post.md \
    --platforms linkedin,x_thread,instagram

# Repurpose for every platform, with a different hook style,
# and export the files to out/my-post/
python3 -m repurposer repurpose examples/sample-blog-post.md --all \
    --hook contrarian --out out/my-post

# Pipe text straight in (paste, then Ctrl+D)
pbpaste | python3 -m repurposer repurpose - --all

# Repurpose every file in a folder
python3 -m repurposer batch examples/ --platforms linkedin,newsletter

# Your history and stats
python3 -m repurposer history
python3 -m repurposer stats

# Export a past session to files
python3 -m repurposer export <session-id> --out out/again
```

## How it works (no API key, no model)

Everything is deterministic, explainable heuristics in pure Python:

1. **Analysis** — sentences are scored by topic-word density and length
   to find the key points; numbers are extracted with their sentence so a
   stat never loses its context; tone is detected from marker words;
   readability is a Flesch score.
2. **Hooks** — six templates filled from the source's own topic, key
   points, and strongest stat, then scored on length, curiosity,
   specificity, and direct address.
3. **Platform formatters** — each one reshapes the same key points to its
   platform's shape (tweet budgets, hashtag counts, word counts).
4. **Scoring** — each output is checked against transparent rules and
   given a score, a grade, and fix suggestions.

Your text never leaves your machine.

## Example output

Source: a 288-word blog post about content marketing.

```
LinkedIn post — 98/100 (A — ready to post)
Are you still doing content marketing the hard way?

How I Get Clients Without Ads.

→ Content marketing changed my business completely
→ In the last 12 months, 80% of my new clients came from content I published
→ First, one good post is never just one post
→ If you are a freelancer, a seller, or a small business owner, stop writing content once

"The best marketing doesn't feel like marketing,"

What's your experience with content marketing?

#ContentMarketing #Clients #Freelancer #Writing #Content
```

## Project structure

```
repurposer/
  analyze.py     # text analysis: topics, key points, quotes, stats, tone
  hooks.py       # 6 hook styles + hook scoring
  platforms.py   # 7 platform formatters
  scoring.py     # transparent 0-100 platform-fit scoring
  store.py       # atomic JSON session store (history + stats)
  export.py      # Markdown + HTML report export
  cli.py         # subcommands: analyze, hooks, repurpose, batch,
                 #   history, stats, export, demo
examples/        # sample blog post, transcript, LinkedIn post
docs/
  PLATFORMS.md   # every platform rule and scoring breakdown
tests/           # 55 unit tests (unittest)
run_tests.py     # python3 run_tests.py
```

## Tests

```bash
python3 run_tests.py
# Ran 55 tests ... OK
```

## Data & privacy

Sessions are stored in `repurposer-data.json` in the current directory
(override with `--data path/to/file.json`). Nothing is uploaded anywhere.
Delete the file to clear your history.

## License

MIT — see `LICENSE`.
