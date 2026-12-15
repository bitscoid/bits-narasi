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
  python check_script.py --list-categories
  python check_script.py --show-modes
  python check_script.py --show-formats
  python check_script.py --series <series-dir> --format stickman --mode long
  python check_script.py --title-slug the-well-that-dried
Exit: 0 pass, 1 errors present.
"""

import argparse
import re
import shutil
import subprocess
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
    "documentary": Format(2.16, 20, 30, False, 1000, 1800, 4000),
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
# mode only decides how many files. 2400 s comes from measurement: a 2471 s
# audio came back complete in one request, while a 1200 s request truncated
# silently on flash-lite. No request timed out up to 174 s of generation.
MODES: dict[str, int] = {
    "short": 60,
    "long": 2400,
}
DEFAULT_MODE = "long"

# One orientation per mode. Portrait work is capped at the short ceiling; long
# episodes are landscape. The agent records this in the episode's meta.json so
# the video stage never has to guess a frame shape.
MODE_ASPECT: dict[str, str] = {
    "short": "9:16",
    "long": "16:9",
}

# Category slugs. Unlike FORMATS these carry no numeric parameters, so the doc
# stays the source of prose while this set guards the folder name: a slug that
# is not here would create a folder the docs never mention.
CATEGORIES: dict[str, str] = {
    "inspirational": "Inspirational / religious",
    "motivational": "Motivational",
    "kids": "Kids / bedtime",
    "horror": "Horror",
    "horror-comedy": "Horror comedy",
    "comedy": "Comedy",
    "slice-of-life": "Slice of life",
    "mystery": "Mystery",
    "thriller": "Thriller",
    "sci-fi": "Sci-fi",
    "fantasy": "Fantasy",
    "folklore": "Folklore Nusantara",
    "mythology": "World mythology",
    "fable": "Fable",
    "drama": "Drama",
    "action": "Action / survival",
    "satire": "Satire",
    "historical": "Historical fiction",
    "history": "History, real events",
    "biography": "Biography",
    "true-crime": "True crime",
    "romance": "Romance light",
    "explainer": "Explainer",
}
DEFAULT_CATEGORY = "inspirational"

# Hard input limit from the model page (gemini-3.8-flash-tts: input 8,192).
# Measured at 1.44 tokens per Indonesian word (6264 words -> 9048 tokens).
# 2400 s at 2.4 wps would be 5760 words and overflow, so the token budget is
# enforced separately from the seconds ceiling.
INPUT_TOKEN_LIMIT = 8192
TOKENS_PER_WORD = 1.44
INPUT_WORD_LIMIT = int(INPUT_TOKEN_LIMIT / TOKENS_PER_WORD)

# Output audio is billed at 25 tokens per second. Used to flag a silent cut:
# real speech sits near the format's wps, so a much faster rate means the audio
# stopped early and the words after the cut were never spoken.
AUDIO_TOKENS_PER_SECOND = 25

# Prebuilt voice names the model documents. Anything else is rejected by the
# server or silently falls back, so the helper checks this before spending a
# daily request. Mirrors references/tts.md; selftest asserts they agree.
VOICES = {
    "Zephyr",
    "Puck",
    "Charon",
    "Kore",
    "Fenrir",
    "Leda",
    "Orus",
    "Aoede",
    "Callirrhoe",
    "Autonoe",
    "Enceladus",
    "Iapetus",
    "Umbriel",
    "Algieba",
    "Despina",
    "Erinome",
    "Algenib",
    "Rasalgethi",
    "Laomedeia",
    "Achernar",
    "Alnilam",
    "Schedar",
    "Gacrux",
    "Pulcherrima",
    "Achird",
    "Zubenelgenubi",
    "Vindemiatrix",
    "Sadachbia",
    "Sadaltager",
    "Sulafat",
}
DEFAULT_VOICE = "Charon"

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
    r"[\[\]{}()|#*_\\]"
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
    if words > INPUT_WORD_LIMIT:
        errors.append(
            f"{words} words, over the {INPUT_WORD_LIMIT}-word input budget "
            f"(about {INPUT_TOKEN_LIMIT} tokens, the model's hard input limit); "
            f"split into another episode"
        )

    return errors, warnings


def truncation_error(
    words: int, seconds: float, wps: float, slack: float = 1.35, floor: float = 3.4
) -> str | None:
    """Flag audio that stopped early.

    A silent truncation returns HTTP 200 with no stop reason, so the only
    signal is the spoken rate: real narration lands near the format's wps, and
    a file that lost its tail speaks far faster than the script implies.

    The floor keeps slow formats honest. `asmr` assumes 1.2 wps, but a normal
    voice reading an asmr script still runs about 2.6; without the floor that
    would look truncated. Pass a calibrated `--wps` to remove the guesswork.
    """
    if seconds <= 0 or words == 0:
        return None
    spoken_rate = words / seconds
    limit = max(wps * slack, floor)
    if spoken_rate > limit:
        lost = words - round(seconds * wps)
        return (
            f"audio looks truncated: {words} words played in {seconds:.1f} s "
            f"({spoken_rate:.2f} words/s, over the {limit:.2f} plausibility "
            f"limit); roughly {lost} words are missing. The model cut the file "
            f"silently. Calibrate with --wps if this voice really speaks that fast."
        )
    return None


TITLE_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def slug_errors(title: str) -> list[str]:
    """Validate the folder name the docs promise for a title.

    The rule in SKILL.md is lowercase ASCII, spaces to `-`, punctuation
    dropped, max 6 words. A wrong slug creates a path the docs never describe,
    so it is checked rather than trusted.
    """
    errors: list[str] = []
    if not TITLE_SLUG.match(title):
        errors.append(
            f"title slug {title!r} is not lowercase ascii words joined by single "
            f"hyphens"
        )
    words = title.split("-")
    if len(words) > 6:
        errors.append(f"title slug {title!r} has {len(words)} words, max 6")
    return errors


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


def probe_path(wav: "Path") -> float | None:
    """Real length of a WAV, or None when ffprobe is unavailable.

    check_script.py stays stdlib-only, so ffprobe is called directly instead of
    importing the runtime module used by the TTS helper.
    """
    probe = shutil.which("ffprobe")
    if not probe:
        for candidate in (
            "/usr/bin/ffprobe",
            "/usr/local/bin/ffprobe",
            "/bin/ffprobe",
            "/opt/homebrew/bin/ffprobe",
            "/snap/bin/ffprobe",
        ):
            if Path(candidate).is_file():
                probe = candidate
                break
    if not probe:
        return None
    try:
        out = subprocess.run(
            [
                probe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(wav),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    try:
        return float(out.stdout.strip())
    except ValueError:
        return None


def show_series(root: "Path", fmt: "Format", mode: str, wps: float | None) -> int:
    """Report every episode under a series folder, with totals.

    The agent used to add twelve word counts by hand and got 7,577 instead of
    8,001, so the totals are computed here.
    """
    from pathlib import Path as _Path

    root = _Path(root)
    eps = sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith("ep"))
    if not eps:
        print(f"FAIL: no epNN folders under {root}")
        return 1
    rate = wps or fmt.wps
    total_words = 0
    total_seconds = 0.0
    total_real = 0.0
    print(f"{'ep':<6}{'words':>7}{'est s':>8}{'real s':>9}  status")
    for ep in eps:
        script = ep / "narrator-script.txt"
        if not script.is_file():
            print(f"{ep.name:<6}{'-':>7}{'-':>8}{'-':>9}  missing narrator-script.txt")
            continue
        text = script.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
        errs, warns = check_script(text, fmt, mode, check_length=False, wps=rate)
        words = count_words(TAG.sub(" ", text))
        est = words / rate
        total_words += words
        total_seconds += est
        wav = ep / "tts" / f"{ep.name}.wav"
        real = ""
        status = (
            "ok" if not errs and not warns else f"{len(errs)} fail {len(warns)} warn"
        )
        if wav.is_file():
            secs = probe_path(wav)
            if secs is not None:
                total_real += secs
                if secs > MODES[mode]:
                    status = f"OVER {MODES[mode]} s"
                real = f"{secs:.1f}"
        print(f"{ep.name:<6}{words:>7}{est:>8.0f}{real:>9}  {status}")
    print(
        f"{'total':<6}{total_words:>7}{total_seconds:>8.0f}"
        f"{total_real:>9.1f}  {len(eps)} episodes"
    )
    print(
        f"budget per file: {INPUT_WORD_LIMIT} words; per-file ceiling: {MODES[mode]} s"
    )
    return 0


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


def show_modes() -> None:
    print(f"{'mode':<8}{'ceiling s':>10}  {'aspect':<7}description")
    notes = {
        "short": "one beat, reels/TikTok; many episodes for a long story",
        "long": "several scene arcs per file; one file covers a 10-minute story",
    }
    for name, seconds in MODES.items():
        print(
            f"{name:<8}{seconds:>10}  {MODE_ASPECT.get(name, '?'):<7}"
            f"{notes.get(name, '')}"
        )
    print()
    print("record mode and aspect in <episode>/meta.json next to the script")
    print()
    print(
        f"input budget: {INPUT_WORD_LIMIT} words, about {INPUT_TOKEN_LIMIT} tokens"
        f" (binds before the clock on dense formats)"
    )
    print("an episode is one output folder; the word count decides how many")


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
        "--category",
        choices=sorted(CATEGORIES),
        help="category slug, checked against the folder-name set; see --list-categories",
    )
    parser.add_argument(
        "--voice",
        choices=sorted(VOICES),
        help=f"prebuilt voice (default {DEFAULT_VOICE})",
    )
    parser.add_argument(
        "--title-slug",
        help="validate the folder name for a title, e.g. the-well-that-dried",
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
        "--show-modes",
        action="store_true",
        help="print the mode ceilings, the input budget, and what an episode is",
    )
    parser.add_argument(
        "--list-categories",
        action="store_true",
        help="print the allowed category slugs",
    )
    parser.add_argument(
        "--series",
        type=Path,
        help="report every epNN folder under this series dir, with totals",
    )
    parser.add_argument(
        "--show-formats", action="store_true", help="print the format table"
    )
    args = parser.parse_args()

    if args.series:
        fmt = FORMATS[args.format]
        return show_series(args.series, fmt, args.mode, args.wps)

    if args.list_tags:
        print("\n".join(sorted(VOCAL_TAGS)))
        return 0
    if args.list_categories:
        for slug in sorted(CATEGORIES):
            print(f"{slug:14} {CATEGORIES[slug]}")
        return 0
    if args.show_formats:
        show_formats()
        return 0
    if args.show_modes:
        show_modes()
        return 0
    if args.title_slug:
        problems = slug_errors(args.title_slug)
        for p in problems:
            print(f"FAIL: {p}")
        if not problems:
            print(f"OK: {args.title_slug}")
        return 1 if problems else 0

    if args.file is None:
        parser.error(
            "script file is required unless --list-tags, --list-categories, "
            "--show-modes or --show-formats"
        )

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
