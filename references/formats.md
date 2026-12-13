# Formats

A **format** is the shape of the script (pace, sentence length, visual rule). A **category** is the content (`categories.md`). They are independent: horror can be a stickman video or an audiobook; an explainer can be drawn or narrated over b-roll.

The agent picks the format in Stage 0 from the topic, the same way it picks the category. Never ask the user which format; state it in the Stage 1 header line.

## Choose the format from the topic

| Topic signal | Format | Why |
|---|---|---|
| Stickman, cartoon, doodle, animation, "motion skill" | `stickman` | default for animated shorts |
| Historical, true crime, biography, "dokumenter", archive, real footage | `documentary` | b-roll and stills, longer narration allowed |
| "Cara kerja", "kenapa", science, how-to, diagram, infographic | `explainer` | one idea per beat, numbers spoken |
| Whiteboard, "papan tulis", hand-drawn sketch | `whiteboard` | one drawn object per beat |
| Kids story, bedtime, picture book, "cerita anak" | `picture-book` | slow, tiny sentences, one image per beat |
| Novel, short story, "cerita", chapter, "audiobook", no visuals implied | `audiobook` | pure narration, no visual constraint |
| Podcast, monolog, "ngobrol", personal talk, motivational voice | `monologue` | spoken feel, contractions allowed |
| ASMR, relaxing, ambient, "tidur", whisper, rain, tapping | `asmr` | very slow, sensory detail |
| Caption, quote, reels text, one-liner, "kutipan", hot take | `caption` | one card per paragraph, punchy |
| Trailer, teaser, promo, "intro", hype | `trailer` | fragments, rising tempo |
| Comic, panel, manga, comic strip | `comic` | one still panel per paragraph |
| Visual novel, game dialogue, "pilihan", second person | `visual-novel` | second person, framed choices |

If two fit, prefer `stickman` for animated work and `audiobook` for prose. Say the pick in one line.

## Format parameters

The authoritative values live in `check_script.py` (`FORMATS`). This table is a mirror for reading; when they differ, the script wins. To print the live values:

```
python scripts/check_script.py --show-formats
```

| slug | wps | max sentence | max scene | visual rule | chunk floor-ceiling (chars) | short mode (≤60 s) |
|---|---|---|---|---|---|---|
| `stickman` | 2.1 | 14 | 18 | yes | 800-1500, hard 4000 | fits, ~126 words |
| `documentary` | 2.16 | 20 | 30 | no | 1000-1800, hard 4000 | too dense, prefer `long` |
| `explainer` | 2.2 | 18 | 24 | no | 1000-1800, hard 4000 | fits, one idea only |
| `whiteboard` | 2.1 | 14 | 18 | yes | 800-1500, hard 4000 | fits, ~126 words |
| `picture-book` | 1.6 | 8 | 12 | yes | 400-800, hard 2000 | fits, ~96 words |
| `audiobook` | 2.4 | 25 | 60 | no | 1200-2000, hard 4000 | too dense, prefer `long` |
| `monologue` | 2.4 | 20 | 50 | no | 1200-2000, hard 4000 | fits, one beat |
| `asmr` | 1.2 | 6 | 10 | no | 300-600, hard 1500 | fits, ~72 words |
| `caption` | 2.5 | 10 | 12 | no | 120-400, hard 600 | fits, best short format |

At the `long` ceiling of 2400 s most formats pass the seconds check easily, but the **5,688-word input budget** caps them first: `audiobook` at 2.4 wps would want 5,760 words, so it is limited to about 2,370 s. `stickman` at 2.1 stops around 5,040 words, inside the budget. The checker enforces both, so write normally and let it tell you when to split.
| `trailer` | 1.8 | 10 | 14 | yes | 200-500, hard 1000 | fits, ~108 words |
| `comic` | 2.1 | 12 | 16 | yes | 500-900, hard 2500 | fits, ~126 words |
| `visual-novel` | 2.2 | 16 | 22 | yes | 800-1500, hard 4000 | tight, prefer `long` |

If you chose the format yourself and the mode is `short`, avoid `documentary` and `audiobook` (too dense for 60 s) and pick a short-friendly one instead. If the user named the format, keep it and say the episode may feel cramped. `long` works with every format.

`wps` = words per second for the duration math. "visual rule" means every paragraph must contain something visible; formats without it may use abstract or sensory lines.

## What stays universal

Regardless of format, the output is still pasted into Gemini 3.8 Flash TTS, so these never change:

- One paragraph = one beat, separated by one blank line.
- Only spoken text plus allowed English vocal tags (see `--list-tags`).
- No SSML, no digits, no labels, no markdown.
- 800-1500 char chunks are the comfort zone for most formats; the chunk range above overrides per format, hard ceiling always wins.
- Style string goes in the AI Studio Style field (manual) or the `--style` argument (API), never in the script.
