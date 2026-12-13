# Contributing

The skill is small: five reference docs, five stdlib scripts.

The skill is portable: no absolute paths anywhere. `runtime.py` locates itself with `Path(__file__).resolve().parent.parent`, the venv lives inside the skill, and the key store is `~/.config/bits-narasi/`. The only user-specific path is `Path.home()`, so the clone works from any install directory on any machine.

## Ground rules

- `scripts/check_script.py` is the single source of truth. `FORMATS`, `CATEGORIES`, `MODES`, `VOICES`, and `VOCAL_TAGS` live there; the docs mirror them and defer with `--show-formats` / `--show-modes` / `--list-categories` / `--list-tags`. Never copy the numbers into prose where they can drift. `selftest.py` asserts that `CATEGORIES` matches the `categories.md` table, `VOICES` matches the `tts.md` list, and every voice named in `SKILL.md` exists in `VOICES`.
- Stdlib only. No new dependency for what Python already does.
- Scripts must stay runnable on Python 3.10+ from any working directory, and must not hardcode absolute paths. CI runs them from the repo root; users run them from wherever they installed the clone.

## Before you push

```sh
python -m py_compile scripts/*.py
python scripts/selftest.py
```

CI runs the same two commands plus the doc tables.

## Changing a format or mode

Edit the table in `check_script.py` first, run `--show-formats`, then update the mirror tables in `references/formats.md` and `references/modes.md`. `scripts/selftest.py` asserts the tag count, so update it if you add or remove a vocal tag.

## Changing the TTS request shape

`references/tts.md` records the shape the server actually accepts, verified live. If Google changes it, change the code first, run one real generation against both models, then update the doc with what the server returned. Do not document a shape you have not tested.
