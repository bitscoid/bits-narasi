# bits-narasi

An agent skill that turns a topic into a paste-ready Indonesian narrator script for **Gemini 3.8 Flash TTS**, then produces the audio through the Gemini API by default.

You give a topic. The agent resolves the mode, format, category, and voice on its own, offers ten titles, recommends an episode split, and writes the final script file into your current working directory. No duration prompts, no format questionnaires.

## What you get

```
<format-slug>/<category-slug>/<title-slug>/ep01/narrator-script.txt   # the whole episode, verbatim transcript
<format-slug>/<category-slug>/<title-slug>/ep01/tts/ep01.wav           # API path
<format-slug>/<category-slug>/<title-slug>/ep01/tts/part-01.txt        # manual path chunks
```

`narrator-script.txt` is the archive and the input to any downstream motion or video skill. The `tts/` folder depends on the delivery path.

## Install

Requirements: Python 3.10+ and an agent that reads `SKILL.md` (OpenCode, Claude Code, or any runtime that supports the `SKILL.md` skill format).

```sh
git clone https://github.com/bitscoid/bits-narasi.git bits-narasi
```

Then move or symlink that folder into whichever directory your agent loads skills from:

| Agent | Skills directory |
|---|---|
| OpenCode (global) | `~/.config/opencode/skills/bits-narasi` |
| OpenCode (project) | `<project>/.opencode/skills/bits-narasi` |
| Claude Code | `~/.claude/skills/bits-narasi` |
| generic `SKILL.md` runtimes | `~/.agents/skills/bits-narasi` |

Only the directory name matters: a folder containing `SKILL.md` is one skill, and the folder name is the skill ID. Nothing except the manual AI Studio path needs to be installed.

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

## Why episodes

An **episode** is one output folder with one `narrator-script.txt`. It is a repair boundary, not a creative unit:

- one request accepts about 8,192 input tokens, roughly 5,688 Indonesian words, so a one-hour script cannot be a single request;
- a long request can come back truncated with HTTP 200, so a bad generation should cost one short file, not the whole story;
- fixing one sentence in a 2400 s file means regenerating 2400 s.

The agent never asks how many episodes. It counts the words and the count falls out: a 10-minute story is one `long` episode, a 90-minute story is three, and a 10-minute story in `short` mode is ten 60 s episodes because the ceiling is 60 s.

## Scripts

| Script | What it does |
|---|---|
| `check_script.py` | validates a script or chunk; single source of truth for formats, categories, voices, tags, modes |
| `tts_generate.py` | one WAV per episode through the Gemini API, with model fallback and real-duration check |
| `setup.py` | readiness report, key store, installs the SDK and ffmpeg when missing |
| `runtime.py` | shared bootstrap: venv, key discovery, ffprobe install. Imported, not run |
| `selftest.py` | asserts the tables, docs, and portability rules stay in sync |

All five are stdlib-only Python. They run from any working directory because they locate the skill with `Path(__file__)`, and the clone works from any install path.

### `check_script.py`

```sh
python scripts/check_script.py ep01/narrator-script.txt --format stickman --category horror --voice Kore --mode short
python scripts/check_script.py ep01/tts/part-01.txt --chunk --format stickman
python scripts/check_script.py --show-formats          # pace, caps, chunk bounds per format
python scripts/check_script.py --show-modes            # ceilings, input budget, what an episode is
python scripts/check_script.py --list-categories       # the 22 category slugs and labels
python scripts/check_script.py --list-tags             # the 41 allowed English vocal tags
python scripts/check_script.py --title-slug the-well-that-dried
```

Options: `--format`, `--mode`, `--category`, `--voice`, `--wps` (calibrated pace), `--chunk`, `--title-slug`, `--list-tags`, `--list-categories`, `--show-modes`, `--show-formats`.

Exit code 0 means pass, 1 means errors. Warnings (over-long scene or sentence) print but do not fail; fix them anyway.

### `tts_generate.py`

```sh
python scripts/tts_generate.py ep01 --format stickman --mode short --voice Charon --style "slow, low, tense narrator"
```

It tries `gemini-3.8-flash-tts`, falls back to `gemini-3.8-flash-lite-tts` on `429`, and stops with a clear message when both are out. It refuses to spend a request on a script that already exceeds the mode ceiling or the 8,192-token input budget, and exits 1 with `SUSPECT: audio looks truncated` when the produced file speaks faster than the script implies.

Options: `--model` (force one), `--style`, `--wps`, `--out` (custom WAV path), `--save-key`, `--no-ask`, `--no-install`.

### `setup.py`

```sh
python scripts/setup.py            # check and fix what it can
python scripts/setup.py --key AQ.. # persist the key, mode 600
python scripts/setup.py --ask      # prompt for the key if missing
python scripts/setup.py --check    # report only, change nothing
python scripts/setup.py --no-install
```

### `selftest.py`

```sh
python scripts/selftest.py         # ok: 12 formats, 22 categories, 2 modes, 41 tags
```

Run it after changing any table; CI runs the same.

## Modes, formats, categories

- **Mode** caps one episode file: `short` 60 s, `long` 2400 s. Unlimited episodes in both. Duration is never an input; `seconds = words / wps`.
- **Format** is the shape of the script: 12 of them, from `stickman` to `audiobook`. Each sets pace, sentence caps, and chunk bounds.
- **Category** is the content: 22 of them, from `horror` to `explainer`, each with its own content limits.
- **Voice** is one of 30 prebuilt names; **style** is one sustained-tone string. Both are chosen by the agent and passed as `--voice` / `--style`.
- **title-slug** is the folder name: lowercase ASCII, 6 words max. Check it with `--title-slug`.

## TTS paths

- **API (default).** One request per episode, real duration verified. Free tier: 10 requests per day per model, per project, resets midnight Pacific.
- **Manual (AI Studio web).** Copy each `tts/part-NN.txt` into the Generate speech panel with the style string. Separate quota from the API, so it still works when the API is exhausted.

Full details, the verified request shape, and the curl recipe live in [`references/tts.md`](references/tts.md).

## Repository layout

```
SKILL.md                       # the agent instructions
CONTRIBUTING.md                # rules for changing tables and the TTS shape
references/
  modes.md                     # ceilings and episode math
  formats.md                   # 12 formats and their signals
  categories.md                # 22 categories and content limits
  story-guidelines.md          # script mechanics and tag rules
  tts.md                       # API shape, voices, cost, rate limits
scripts/
  check_script.py              # validator, single source of truth
  runtime.py                   # venv bootstrap, key discovery, ffprobe install
  setup.py                     # readiness report and key store
  tts_generate.py              # API helper with fallback chain
  selftest.py                  # stdlib self-check for the tables
```

## License

MIT. See [`LICENSE`](LICENSE).
