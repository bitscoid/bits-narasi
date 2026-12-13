# Script mechanics for Gemini 3.8 Flash TTS

This file covers mechanics only, all formats and categories. Format parameters (pace, sentence/scene caps, chunk bounds) live in `check_script.py`; categories and content limits live in `categories.md`.

Gemini 3.8 Flash TTS is the only target. Its transcript is verbatim: the TTS reads everything in the file, so the script contains only spoken words plus allowed English vocal tags.

## Rules for every format

- One paragraph = one beat. Separate beats with one blank line. The pause helps the edit cut on the voice.
- No title, scene numbers, `[SFX]`, director notes, or character name labels. No symbols the TTS would read: brackets, pipes, asterisks, underscores, or a literal `\n`. Paragraph breaks are blank lines, not the characters backslash-n.
- Numbers, times, and abbreviations are written out ("two in the morning at thirty past"). Digits in the script = checker failure.
- One voice reads everything, so dialogue needs a clear lead-in of who speaks ("then she whispers...").
- Natural spoken language. Show through action, sound, and objects, not adjectives like "creepy" or "funny".
- Sentence and scene caps come from the format. Run `python scripts/check_script.py --show-formats` for the live numbers. Do not guess.
- Word count becomes seconds: `words / wps`. The mode sets the ceiling per episode, see `modes.md`; the checker fails an episode that runs past it.

## Rules that depend on the format

The format sets four things. When the format's `visual` flag is true, every paragraph must contain something visible: a place, object, movement, or reaction. When false, abstract, sensory, or argumentative lines are allowed.

| Format | Shape |
|---|---|
| `stickman` | one scene per paragraph, visible action only, short lines |
| `whiteboard` | one drawn object or arrow per paragraph |
| `comic` | one still panel per paragraph, pose and prop readable |
| `trailer` | fragments, rising tempo, visible cuts |
| `visual-novel` | second person, present tense, framed as choices |
| `picture-book` | one image per paragraph, very short, gentle |
| `documentary` | b-roll and stills allowed, longer narration, dates spoken |
| `explainer` | one idea per beat, numbers spoken, cause then effect |
| `audiobook` | pure prose narration, no visual constraint, scenes may run long |
| `monologue` | spoken feel, contractions, direct address, no visual constraint |
| `asmr` | sensory detail, very slow, no visual constraint |
| `caption` | one card per paragraph, punchy, front-loaded hook |

## Twists and clues (any format)

- Plant at least 2 clues early. On a rewatch or re-listen they must feel obvious.
- Point the audience's suspicion at the wrong place using a rule stated at the start.
- Avoid "it was all a dream" because it feels like a cheat.
- Horror-specific patterns (the one hiding is the threat, the safe place is the nest, the narrator is already dead) work in thriller and mystery too.

## Inline vocal tags (optional, English)

Prefix a hard pause or a breath with an English angle-bracket tag, for example `<short pause>`, `<long pause>`, `<breath>`, `<sigh>`, `<whisper>`, `<gasp>`, `<scream>`, `<laugh>`. Keep them rare: `...` and paragraph breaks already carry most pacing.

The whitelist lives in `check_script.py`. Do not keep a second copy here that can drift. To see the exact allowed tags:

```
python scripts/check_script.py --list-tags
```

Any tag outside that list fails the check, because the TTS would read it literally or drop it. A tag glued to a word also fails.

## What does not belong in the script

- SSML or speed/pitch markup. Gemini 3.8 has no SSML. Use the tags above.
- Sustained style ("slow gravelly dread", "playful and light"). That goes in the AI Studio Style field (manual) or the `--style` argument (API), not the transcript. Give it to the user as one short string in the reply.
- Anything that names a model, voice, or a second TTS engine. This skill only writes for Gemini 3.8 Flash TTS.
