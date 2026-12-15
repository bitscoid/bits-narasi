# Modes and episode ceilings

A **mode** sets the maximum length of one episode file. It does not set how long the whole story is. The story decides its own length; the mode only caps each file and therefore how many episodes it needs.

Never ask the user "how many seconds?" and never ask "how many episodes?". Resolve the mode, write the script, count the words, and the episode count falls out of it.

When the prompt says "lengkap" or "full", the idea rows are the proposed episode list, not alternatives, and the count is whatever the topic needs. The agent should offer `semua` so the whole history is written in order, one validated file at a time. There is no upper bound on episode count; a 24-prophet series is 24 episodes.

## Why an "episode" exists at all

An episode is not a creative unit the user has to think about. It is one output folder holding one `narrator-script.txt`, and it exists for three concrete reasons:

1. **The model has hard input limits.** One request accepts about 8,192 input tokens, roughly 5,688 Indonesian words. Past that the API returns `429`, so a one-hour script cannot be a single request no matter what.
2. **Silent truncation is real.** A long request can come back with HTTP 200 and a cut tail. Smaller files mean a bad generation costs one short file, not the whole story.
3. **Regeneration is cheap.** Fixing one sentence in a 2400 s file means regenerating 2400 s. Fixing it in a 60 s file costs almost nothing.

So an episode is a repair boundary, not an artistic one. The user is not asked to pick it; the word count decides it. A 10-minute story is one `long` episode. A 90-minute story is three. A 10-minute story in `short` mode is ten 60 s episodes, because the ceiling is 60 s, not because anyone wanted ten parts.

## Picking the mode

| Signal in the request | Mode |
|---|---|
| "shorts", "TikTok", "reels", "short", "vertikal", "30 detik", "under a minute" | `short` |
| "lengkap", "full", "sejarah", "series", "part 1", "episode", "long", "YouTube" | `long` |

If neither is stated, decide whether the topic itself leans one way:

- `short` when the idea is one beat, one joke, one image, or one reveal.
- `long` when the request is a whole story, a list topic, or a subject that needs
  several arcs.
- **Ask once** when it could plausibly be either, in the Stage 1 header line:
  `Short (≤60 s, 9:16) / Long (≤40 min, 16:9) / Auto (saya pilih sesuai topik)?`

`Auto` is an answer, not a refusal: pick `short` or `long` from the topic, say why
in one line, and continue as if the user had named it. If the user ignores the
question, resolve it the same way at Stage 2 and state the choice.

Aspect follows the mode either way, so `Auto` never leaves the frame undecided.
Never ask "how many seconds?", and never ask this more than once.

## Ceilings

| Mode | Max one episode | Typical | Episodes | Notes |
|---|---|---|---|---|
| `short` | 60 s | 30-55 s | as many as needed | one beat, one twist, no slow build |
| `long` | 2400 s (40 min) | 600-1800 s | as many as needed | room for several scene arcs; manual path needs ~8-40 chunks |

Print the live values with `python scripts/check_script.py --show-modes`, which also restates the input budget and what an episode is.

`2400 s` is measured, not guessed. A 2471 s narration came back complete in one request, and no request timed out up to 174 s of generation time. Two hard limits sit above it and both are enforced by the checker:

- **Input tokens: 8,192.** At about 1.44 tokens per Indonesian word that is `5,688` words. 2400 s at 2.4 wps would be 5760 words and overflow, so the token budget, not the clock, is often the real cap. The checker fails any script over `5,688` words (`INPUT_WORD_LIMIT` in `check_script.py`).
- **Silent truncation.** One `gemini-3.8-flash-lite-tts` run returned 879.7 s from a script that should have run 1200 s, with HTTP 200 and no stop reason. Length alone does not guarantee completeness, so split on content, not on ambition: an episode you can re-generate cheaply is better than one long take you cannot verify.

Split when the narration would run past 2400 s or past the word budget, not before.

Both modes allow unlimited episodes. A 10-minute story in `short` mode is 10-20 episodes of 30-60 seconds, not one file. A 10-minute story in `long` mode is one episode; a 90-minute story is 3 episodes of 30 minutes.

## Orientation follows the mode

Mode sets the frame shape as well as the ceiling:

| Mode | Aspect | Ceiling | Platform it implies |
|---|---|---|---|
| `short` | `9:16` | 60 s | reels, TikTok, Shorts: portrait, one beat |
| `long` | `16:9` | 2400 s | YouTube and long-form: landscape, several arcs |

Portrait work never exceeds 60 s per episode, so a long story becomes a series of
portraits, never one portrait file. Change the aspect only when the user names an
orientation: "landscape 45 detik" is `short` in `16:9`; "vertikal 10 menit" is
several `short` episodes, not one.

Record it in `<episode>/meta.json` together with format, category, mode, and
voice. The video stage reads that file and does not pick a frame shape again.

## Words follow from the ceiling

The script length is capped by the episode ceiling and the format's pace:

```
max words per episode = ceiling seconds × wps of the format
```

Examples at the `short` ceiling of 60 s: `stickman` 2.1 → 126 words, `caption` 2.5 → 150 words, `asmr` 1.2 → 72 words. At the `long` ceiling of 2400 s: `audiobook` 2.4 → 5760 words, but the 5688-word token budget binds first, so cap it there. `stickman` at 2.1 → 5040 words and stays inside the budget.

Write to the ceiling or below. A `short` episode at 20 seconds is fine; the point is never to exceed 60. A `long` episode at 10 minutes is fine; the point is never to exceed 2400 s or the word budget.

## Structure per mode

`short` episodes must open with the conflict in the first sentence, because there is no room for setup. One idea, one turn, one hard ending. No cliffhanger across shorts unless the user asked for a series.

`long` episodes may open with a scene, then build. Each episode holds one event, virtue, or discovery, and answers the previous cliffhanger in the first five seconds.

## Chunking per episode (manual path only)

The API path sends one request per episode and never chunks. Chunks exist only for manual AI Studio paste:

- `short` episode (≤60 s): almost always one chunk, one `part-01.txt`.
- `long` episode (≤2400 s): split into chunks on the format's range. A 40-minute episode at 1000-1800 chars per chunk is roughly 8-40 files. Prefer several shorter `long` episodes over one 40-minute episode with forty chunks; pasting forty chunks by hand is where mistakes happen.
- Both: never split an episode file mid-sentence, and never merge two episodes into one chunk.
