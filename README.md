# bits-narasi

An agent skill that turns a topic into a paste-ready Indonesian narrator script for **Gemini 3.8 Flash TTS**, then produces the audio through the Gemini API by default.

You give a topic. The agent resolves the mode, format, category, and voice on its own, offers ten titles, recommends an episode split, and writes the final script file into your current working directory. No duration prompts, no format questionnaires.

## What you get

```
output/<format>/<category>/<title>/ep01/narrator-script.txt   # the whole episode, verbatim transcript
output/<format>/<category>/<title>/ep01/tts/ep01.wav           # API path
output/<format>/<category>/<title>/ep01/tts/part-01.txt        # manual path chunks
```

`narrator-script.txt` is the archive and the input to any downstream motion or video skill. The `tts/` folder depends on the delivery path.

## Install

Requirements: Python 3.10+ and an agent that reads `SKILL.md` (OpenCode, Claude Code, or any runtime that supports the `SKILL.md` skill format).

```sh
git clone https://github.com/bitscoid/bits-narasi.git ~/.skills/bits-narasi
```

Point your agent's skills directory at the clone, or copy the folder into wherever it loads skills from. Nothing else to install for the manual AI Studio path.

For the API path nothing needs installing by hand. The helper provisions a skill-local `.venv` and installs `google-genai` on first run, then reuses it.

Set the key once, either way:

```sh
python scripts/setup.py --key "AQ...."     # saves to ~/.config/bits-narasi/.env, mode 600
export GEMINI_API_KEY="..."                # this shell only
```

The helper also reads `GEMINI_API_KEY` from `./.env`, `~/.config/bits-narasi/.env`, and `~/.env`, so a saved key needs no shell setup. Run `python scripts/setup.py` for a readiness report, or `--check` to inspect without changing anything.

`ffmpeg`/`ffprobe` install themselves through the system package manager on first need; they give the real WAV duration and the silent-truncation check. Without them duration is only estimated.

## Use

Ask the agent for a topic, or invoke the skill directly:

```
/bits-narasi Cerita Para Nabi
topik: zombie di kos, 60 detik, plot twist
format explainer: cara kerja otak
```

The agent runs four stages: resolve, ten ideas, episode split, script. You reply `go` at the split and it writes and validates the file.

## Scripts

Both scripts are stdlib-only Python and run from the skill folder. `check_script.py` is the single source of truth for format parameters, so the docs never drift.

```sh
python scripts/check_script.py --show-formats          # pace, caps, chunk bounds per format
python scripts/check_script.py --list-tags             # the 41 allowed English vocal tags
python scripts/check_script.py ep01/narrator-script.txt --format stickman --mode short
python scripts/check_script.py ep01/tts/part-01.txt --chunk --format stickman
```

Exit code 0 means pass, 1 means errors. Warnings (over-long scene or sentence) print but do not fail; fix them anyway.

Validate the validator itself after changing the tables:

```sh
python scripts/selftest.py
```

`tts_generate.py` writes one WAV per episode through the Gemini API:

```sh
python scripts/tts_generate.py ep01 --format stickman --mode short --voice Charon --style "slow, low, tense narrator"
```

It tries `gemini-3.8-flash-tts`, falls back to `gemini-3.8-flash-lite-tts` on `429`, and stops with a clear message when both are out. It refuses to spend a request on a script that already exceeds the mode ceiling or the 8,192-token input budget, and exits 1 with `SUSPECT: audio looks truncated` when the produced file speaks faster than the script implies, which is how a silent model truncation shows up.

## Modes, formats, categories

- **Mode** caps one episode file: `short` 60 s, `long` 2400 s. Unlimited episodes in both. Duration is never an input; `seconds = words / wps`.
- **Format** is the shape of the script: 12 of them, from `stickman` to `audiobook`. Each sets pace, sentence caps, and chunk bounds.
- **Category** is the content: 22 of them, from `horror` to `explainer`, each with its own content limits.

## TTS paths

- **API (default).** One request per episode, real duration verified. Free tier: 10 requests per day per model, per project, resets midnight Pacific.
- **Manual (AI Studio web).** Copy each `tts/part-NN.txt` into the Generate speech panel with the style string. Separate quota from the API, so it still works when the API is exhausted.

Full details, the verified request shape, and the curl recipe live in [`references/tts.md`](references/tts.md).

## Repository layout

```
SKILL.md                       # the agent instructions
references/
  modes.md                     # ceilings and episode math
  formats.md                   # 12 formats and their signals
  categories.md                # 22 categories and content limits
  story-guidelines.md          # script mechanics and tag rules
  tts.md                       # API shape, voices, cost, rate limits
scripts/
  check_script.py              # validator, single source of truth
  tts_generate.py              # API helper with fallback chain
```

## License

MIT. See [`LICENSE`](LICENSE).
