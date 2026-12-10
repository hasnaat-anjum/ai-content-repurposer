# Platform rules

Every platform formatter in `repurposer/platforms.py` follows the rules
below, and every output is scored against them in
`repurposer/scoring.py` (0-100, grade A-F, with concrete suggestions).
Nothing is hidden: if a post scores 72, the suggestions say exactly why.

## LinkedIn post (`linkedin`)

- 100-250 words (full marks in this band; shorter scales down, longer is cut).
- Starts with a hook, then the source's own headline or first key point.
- Up to 4 key points as `→` bullets.
- A quotable line from the source, when one exists.
- Ends with a question ("What's your experience with ...?") to invite comments.
- 3-5 hashtags, taken from the source's own topics.

## X / Twitter thread (`x_thread`)

- One tweet per key point, each at most 280 characters.
- Tweets are numbered `1/N`, `2/N`, ... so the thread reads in order.
- First tweet is the hook; last tweet is the call to action.
- 3-12 tweets is the healthy range.

## Instagram caption (`instagram`)

- Hook first, then the source's headline and up to 3 key points (`✓` bullets).
- "Save this for later" call to action.
- 5-10 hashtags at the end (Instagram discovery needs them).

## Facebook post (`facebook`)

- Short and conversational: hook + up to 2 key points.
- Ends with a question and an invitation to comment.

## Newsletter section (`newsletter`)

- 3 subject-line options to choose from.
- Hook + headline + "Here's the short version" bullets.
- A "Worth remembering" stat line when the source contains a number.
- 100-600 words.

## YouTube video script (`video_script`)

- 3 title options, a 15-second hook, 3 beats of ~60 seconds each,
  and an outro call to action.
- A quotable line from the source, when one exists.

## Short video script (`short_video`, 30s or 60s)

- Timed beats with start times and on-screen text for each beat.
- Hook in the first 3 seconds, call to action in the last 5 seconds.

## Hook styles

Six styles, each a different pattern: `question`, `number`,
`bold_claim`, `story`, `contrarian`, `how_to`. `hooks` lists all six
with a 0-100 score each, best first. A hook scores on length
(under 90 characters is best), a question or a promise, a number,
direct address ("you"), and no filler words.

## How scoring works

- **LinkedIn:** length 35, question 20, hashtags 15, call to action 15,
  hook strength 15.
- **X thread:** all tweets in budget 40, thread length 20, hook 20,
  final call to action 20.
- **Instagram:** length 30, hashtags 25, call to action 20, hook 25.
- **Newsletter:** length 40, call to action 30, hook/promise 30.
- **Video scripts:** beats 40, hook 25, outro 20, titles 15.
