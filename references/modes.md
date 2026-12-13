# Modes and episode ceilings

A **mode** sets the maximum length of one episode file. It does not set how long the whole story is. The story decides its own length; the mode only caps each file and therefore how many episodes it needs.

Never ask the user "how many seconds?" and never ask "how many episodes?". Resolve the mode, write the script, count the words, and the episode count falls out of it.

## Picking the mode

| Signal in the request | Mode |
|---|---|
| "shorts", "TikTok", "reels", "short", "vertikal", "30 detik", "under a minute" | `short` |
| "lengkap", "full", "sejarah", "series", "part 1", "episode", "long", "YouTube" | `long` |

If neither is stated, default it: `long` for prose or "complete" requests, `short` for reels, TikTok, shorts, or memes. Only if the topic gives no signal at all, ask once in the Stage 1 header line: `Short (≤60 s per episode) atau long (≤5 min per episode)?` Never ask anything else.

## Ceilings

| Mode | Max one episode | Typical | Episodes | Notes |
|---|---|---|---|---|
| `short` | 60 s | 30-55 s | as many as needed | one beat, one twist, no slow build |
| `long` | 300 s | 120-240 s | as many as needed | room for a scene arc; 2-4 manual chunks per episode |

Hard model limit is ~655 seconds of audio per TTS call and it truncates silently. `300 s` is the practical ceiling for `long` because AI Studio free tier slows and times out well before 655, and because a manual copy-paste workflow cannot babysit a 10-minute generation. Do not exceed 300 s per episode even if the model allows it.

Both modes allow unlimited episodes. A 10-minute story in `short` mode is 10-20 episodes of 30-60 seconds, not one file. A 10-minute story in `long` mode is 2-4 episodes of 2.5-5 minutes.

## Words follow from the ceiling

The script length is capped by the episode ceiling and the format's pace:

```
max words per episode = ceiling seconds × wps of the format
```

Examples at the `short` ceiling of 60 s: `stickman` 2.1 → 126 words, `caption` 2.5 → 150 words, `asmr` 1.2 → 72 words. At the `long` ceiling of 300 s: `audiobook` 2.4 → 720 words.

Write to the ceiling or below. A `short` episode at 20 seconds is fine; the point is never to exceed 60.

## Structure per mode

`short` episodes must open with the conflict in the first sentence, because there is no room for setup. One idea, one turn, one hard ending. No cliffhanger across shorts unless the user asked for a series.

`long` episodes may open with a scene, then build. Each episode holds one event, virtue, or discovery, and answers the previous cliffhanger in the first five seconds.

## Chunking per episode (manual path only)

The API path sends one request per episode and never chunks. Chunks exist only for manual AI Studio paste:

- `short` episode (≤60 s): almost always one chunk, one `part-01.txt`.
- `long` episode (≤300 s): split into chunks on the format's range, 2-4 files typically.
- Both: never split an episode file mid-sentence, and never merge two episodes into one chunk.
