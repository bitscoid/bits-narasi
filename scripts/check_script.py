#!/usr/bin/env python3
"""Check a narrator script for Gemini 3.8 Flash TTS.

Catches text the TTS would read aloud literally (labels, digits, unknown
angle-bracket tags), sentence/scene length for the chosen format, and the
episode length against the mode ceiling. The story sets its own total length;
the mode only caps how long one file may run. There is no duration input; the
word count gives the seconds.

Only Gemini 3.8 Flash TTS is supported. Vocal tags stay in English even for an
Indonesian transcript. Sustained style goes in the speech_metadata.style field,
never inside the script.

FORMATS and MODES are the single source of truth for per-format pace, caps,
chunk bounds, and episode ceilings. Docs mirror them; this file wins.

Usage:
  python check_script.py <episode.txt> --format stickman --mode short [--wps 2.4]
  python check_script.py <chunk.txt> --chunk --format stickman
  python check_script.py --list-tags
  python check_script.py --show-formats
Exit: 0 pass, 1 errors present.
"""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Format:
    wps: float
    max_sentence: int
    max_scene: int
    visual: bool
    chunk_low: int
    chunk_high: int
    chunk_hard: int


# Authoritative per-format parameters. Default format is stickman.
FORMATS: dict[str, Format] = {
    "stickman": Format(2.1, 14, 18, True, 800, 1500, 4000),
    "documentary": Format(2.3, 20, 30, False, 1000, 1800, 4000),
    "explainer": Format(2.2, 18, 24, False, 1000, 1800, 4000),
    "whiteboard": Format(2.1, 14, 18, True, 800, 1500, 4000),
    "picture-book": Format(1.6, 8, 12, True, 400, 800, 2000),
    "audiobook": Format(2.4, 25, 60, False, 1200, 2000, 4000),
    "monologue": Format(2.4, 20, 50, False, 1200, 2000, 4000),
    "asmr": Format(1.2, 6, 10, False, 300, 600, 1500),
    "caption": Format(2.5, 10, 12, False, 120, 400, 600),
    "trailer": Format(1.8, 10, 14, True, 200, 500, 1000),
    "comic": Format(2.1, 12, 16, True, 500, 900, 2500),
    "visual-novel": Format(2.2, 16, 22, True, 800, 1500, 4000),
}
DEFAULT_FORMAT = "stickman"

# Mode caps the length of one episode file. The story sets its own total; the
# mode only decides how many files. Hard TTS model limit ~655 s truncates
# silently, so long mode stays at 300 s even though the model allows more.
MODES: dict[str, int] = {
    "short": 60,
    "long": 300,
}
DEFAULT_MODE = "long"

# Inline vocal tags Gemini 3.8 Flash TTS renders (English only), per its docs.
VOCAL_TAGS = {
    "argh",
    "breath",
    "heavy breath",
    "exhales",
    "cackle",
    "cheer",
    "chuckle",
    "chuckles",
    "cough",
    "cry",
    "gasp",
    "giggle",
    "groan",
    "growl",
    "grunt",
    "grr",
    "hiss",
    "laugh",
    "laughter",
    "moan",
    "pant",
    "pff",
    "phew",
    "scream",
    "shout",
    "shriek",
    "sigh",
    "sighs",
    "sneeze",
    "snicker",
    "snort",
    "sob",
    "throat-clearing",
    "tsk",
    "whimper",
    "whisper",
    "whispers",
    "whispering",
    "yawn",
    "short pause",
    "long pause",
}
TAG = re.compile(r"<([^<>]*)>")

LABELS = re.compile(
    r"[\[\]{}()|#*_]"
    r"|^\s*(?:s\d+\b|(?:scene|adegan|babak|episode)\s*\d|(?:narator|judul|sfx)\s*:)",
    re.MULTILINE,
)
DIGITS = re.compile(r"\d")
SENTENCE_END = (".", "?", "!", "…", ">", '"', "'")


def count_words(text: str) -> int:
    return sum(bool(re.search(r"\w", token)) for token in text.split())


def split_scenes(text: str) -> list[str]:
    return [p for p in re.split(r"\n[ \t]*\n", text) if p.strip()]


def check_tags(script: str) -> list[str]:
    errors = [
        f"unknown vocal tag <{t.strip()}>, not in the Gemini 3.8 whitelist; "
        f"run --list-tags"
        for t in TAG.findall(script)
        if t.strip().lower() not in VOCAL_TAGS
    ]
    for m in TAG.finditer(script):
        before = script[m.start() - 1] if m.start() else " "
        after = script[m.end()] if m.end() < len(script) else " "
        if before.isalnum() or after.isalnum():
            errors.append(
                f"tag <{m.group(1).strip()}> glued to a word; put one space on each side"
            )
    return errors


def clean_text_errors(script: str) -> list[str]:
    errors: list[str] = []
    if m := LABELS.search(script):
        errors.append(f"label or symbol the TTS would read aloud: {m.group(0)!r}")
    if m := DIGITS.search(script):
        start = max(0, m.start() - 15)
        errors.append(
            f"digit {m.group(0)!r} in {script[start : m.end() + 15]!r}; "
            f"write numbers out in words"
        )
    errors.extend(check_tags(script))
    return errors


def check_script(
    script: str,
    fmt: Format,
    mode: str,
    check_length: bool = True,
    wps: float | None = None,
) -> tuple[list[str], list[str]]:
    """Check one episode file against its format and mode ceiling."""
    errors = clean_text_errors(script)
    warnings: list[str] = []
    spoken = TAG.sub(" ", script)

    if not check_length:
        return errors, warnings

    for i, scene in enumerate(split_scenes(spoken), 1):
        if (n := count_words(scene)) > fmt.max_scene:
            warnings.append(f"scene {i}: {n} words, split into two scenes")
        for sentence in re.split(r"(?<=[.!?])\s+", scene):
            if (n := count_words(sentence)) > fmt.max_sentence:
                warnings.append(f"scene {i}: sentence of {n} words too long")

    words = count_words(spoken)
    rate = wps if wps else fmt.wps
    seconds = words / rate
    ceiling = MODES[mode]
    if seconds > ceiling:
        errors.append(
            f"~{seconds:.0f} seconds at {rate} wps, over the {mode} ceiling of "
            f"{ceiling} s per episode; split into another episode"
        )

    return errors, warnings


def check_chunk(script: str, fmt: Format) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    chars = len(script)
    if chars > fmt.chunk_hard:
        errors.append(
            f"{chars} chars, over the {fmt.chunk_hard} ceiling for this format; "
            f"AI Studio may truncate the audio"
        )
    if not fmt.chunk_low <= chars <= fmt.chunk_high:
        warnings.append(
            f"{chars} chars, outside the {fmt.chunk_low}-{fmt.chunk_high} comfort range"
        )

    tail = script.rstrip()
    if tail.endswith(">") and "<" in tail:
        tail = tail.rsplit("<", 1)[0].rstrip()
    if tail and not tail.endswith(SENTENCE_END):
        errors.append(
            "chunk ends mid-sentence; a pasted chunk must stop on . ! ? … or a tag"
        )

    return errors, warnings


def show_formats() -> None:
    print(
        f"{'format':<14}{'wps':>5}{'sent':>6}{'scene':>7}{'visual':>8}"
        f"{'chunk low':>11}{'chunk high':>12}{'hard':>7}"
    )
    for name, f in FORMATS.items():
        print(
            f"{name:<14}{f.wps:>5}{f.max_sentence:>6}{f.max_scene:>7}"
            f"{str(f.visual):>8}{f.chunk_low:>11}{f.chunk_high:>12}"
            f"{f.chunk_hard:>7}"
        )


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("file", type=Path, nargs="?", help="narrator script file")
    parser.add_argument(
        "--mode",
        default=DEFAULT_MODE,
        choices=sorted(MODES),
        help=f"episode ceiling: short={MODES['short']}s, long={MODES['long']}s "
        f"(default {DEFAULT_MODE})",
    )
    parser.add_argument(
        "--chunk",
        action="store_true",
        help="validate a paste-ready TTS chunk: skip word count, enforce char bounds",
    )
    parser.add_argument(
        "--format",
        default=DEFAULT_FORMAT,
        choices=sorted(FORMATS),
        help=f"script format (default {DEFAULT_FORMAT}); see --show-formats",
    )
    parser.add_argument(
        "--wps",
        type=float,
        help="override words per second for this voice, from calibration",
    )
    parser.add_argument(
        "--list-tags", action="store_true", help="print the allowed vocal tags"
    )
    parser.add_argument(
        "--show-formats", action="store_true", help="print the format table"
    )
    args = parser.parse_args()

    if args.list_tags:
        print("\n".join(sorted(VOCAL_TAGS)))
        return 0
    if args.show_formats:
        show_formats()
        return 0

    if args.file is None:
        parser.error("script file is required unless --list-tags or --show-formats")

    if not args.file.is_file():
        print(f"FAIL: file not found: {args.file}")
        return 1

    script = args.file.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
    if not script:
        print("FAIL: file is empty")
        return 1

    fmt = FORMATS[args.format]
    errors, warnings = check_script(
        script, fmt, args.mode, check_length=not args.chunk, wps=args.wps
    )
    if args.chunk:
        c_errors, c_warnings = check_chunk(script, fmt)
        errors.extend(c_errors)
        warnings.extend(c_warnings)

    for w in warnings:
        print("WARN: " + w)
    for e in errors:
        print("FAIL: " + e)
    if errors:
        return 1

    spoken = TAG.sub(" ", script)
    words = count_words(spoken)
    scenes = len(split_scenes(spoken))
    rate = args.wps if args.wps else fmt.wps
    seconds = words / rate
    print(
        f"PASS [{args.format}/{args.mode}]: {words} words, {scenes} scenes, "
        f"{len(script)} chars, ~{seconds:.0f} s (ceiling {MODES[args.mode]} s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
