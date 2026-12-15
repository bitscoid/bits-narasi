#!/usr/bin/env python3
"""Self-check for check_script.py. No framework, no fixtures on disk.

Run: python scripts/selftest.py
Exit 0 when every assertion holds.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check_script as cs  # noqa: E402

OK = "Two in the morning, my name is called from behind the door.\n\nThe voice is exactly my mother's. <short pause>"
DIGIT = "It happened at 2 in the morning."
LABEL = "[SFX] door creaks."
BAD_TAG = "He turns. <dramatic sting>"
GLUED = "He turns<breath> and walks."
LONG = "word " * 400

assert cs.FORMATS and cs.MODES, "format/mode tables must not be empty"
assert len(cs.VOCAL_TAGS) == 41, len(cs.VOCAL_TAGS)

errs, _ = cs.check_script(OK, cs.FORMATS["stickman"], "short", wps=2.1)
assert not errs, errs

assert any("digit" in e for e in cs.clean_text_errors(DIGIT))
assert any("label" in e for e in cs.clean_text_errors(LABEL))
assert any("unknown vocal tag" in e for e in cs.clean_text_errors(BAD_TAG))
assert any("glued" in e for e in cs.clean_text_errors(GLUED))

errs, _ = cs.check_script(LONG, cs.FORMATS["stickman"], "short", wps=2.1)
assert any("over the short ceiling" in e for e in errs), errs

# The 2400 s long ceiling must not fire on a normal long episode, and the input
# token budget must fire on its own once words exceed it.
mid = "kata " * 2000
errs, _ = cs.check_script(mid, cs.FORMATS["audiobook"], "long", wps=2.4)
assert not any("ceiling" in e for e in errs), errs
assert cs.MODES["long"] == 2400, cs.MODES["long"]
assert cs.INPUT_WORD_LIMIT == 5688, cs.INPUT_WORD_LIMIT
assert sorted(cs.MODES) == ["long", "short"], sorted(cs.MODES)
assert cs.MODE_ASPECT == {"short": "9:16", "long": "16:9"}, cs.MODE_ASPECT

over = "kata " * (cs.INPUT_WORD_LIMIT + 10)
errs, _ = cs.check_script(over, cs.FORMATS["stickman"], "long", wps=2.1)
assert any("input budget" in e for e in errs), errs

# Truncation detection: a cut tail speaks faster than the script implies.
assert cs.truncation_error(3132, 879.7, 2.4) is not None  # the real failure
assert cs.truncation_error(6264, 2471.1, 2.4) is None  # the real complete run
assert cs.truncation_error(810, 356.6, 2.1) is None
assert cs.truncation_error(0, 0, 2.4) is None
# A slow format read at normal speed must not be called truncated.
assert cs.truncation_error(72, 28, 1.2) is None  # asmr, normal pace
assert cs.truncation_error(150, 40, 1.2) is not None  # asmr, too fast to be real

errs, _ = cs.check_chunk("ends mid sentence", cs.FORMATS["caption"])
assert any("mid-sentence" in e for e in errs), errs

errs, _ = cs.check_chunk("Short. Done.", cs.FORMATS["caption"])
assert not errs, errs

# Runtime bootstrap: env files parse, and the key store has the expected shape.
import os  # noqa: E402
import tempfile  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import runtime  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    env_file = Path(tmp) / ".env"
    env_file.write_text(
        'export GEMINI_API_KEY="AQ.fake-value"\n# comment\n', encoding="utf-8"
    )
    parsed = runtime.parse_env_file(env_file)
    assert parsed["GEMINI_API_KEY"] == "AQ.fake-value", parsed

# A discovered key must never leak into stdout; find_key returns it, printing is
# the caller's job.
key, source = runtime.find_key()
assert key is None or key == os.environ.get("GEMINI_API_KEY", key)
assert runtime.SAVED_KEY_FILE.parent.name == "bits-narasi"

# ffprobe detection must survive a narrow PATH, and an installer must be named
# for every machine this skill can plausibly run on.
assert set(runtime.FFPROBE_FALLBACK_PATHS) >= {"/usr/bin/ffprobe"}
assert len(runtime.FFMPEG_INSTALLERS) >= 5
if runtime.ffprobe_path() is not None:
    assert Path(runtime.ffprobe_path()).is_file()

# Portability guard: the skill must work from any install directory on any
# machine, so no file may embed a machine-specific absolute path. `Path.home()`
# and `Path(__file__)` are how code stays location-free.
import re  # noqa: E402

PATTERNS = [
    re.compile(r"/root/"),
    re.compile(r"/home/[a-z]"),
    re.compile(r"/Users/[A-Za-z]"),
    re.compile(r"[A-Za-z]:\\\\"),
    re.compile(r"/tmp/"),
]
skill_root = Path(__file__).resolve().parent.parent
offenders = []
for path in skill_root.rglob("*"):
    if not path.is_file() or ".git" in path.parts or ".venv" in path.parts:
        continue
    if path.name == "selftest.py":  # this file holds the patterns literally
        continue
    if path.suffix not in {".py", ".md", ".yml", ".yaml", ".json", ".txt"}:
        continue
    text = path.read_text(encoding="utf-8", errors="replace")
    for pattern in PATTERNS:
        if pattern.search(text):
            offenders.append(f"{path.relative_to(skill_root)}: {pattern.pattern}")
assert not offenders, offenders

# Categories exist only as slugs plus prose, so prove the code set and the doc
# table agree. A slug in one and not the other creates a folder the docs do not
# describe, or documents a folder the code rejects.
import re as _re  # noqa: E402

cat_doc = (skill_root / "references" / "categories.md").read_text(encoding="utf-8")
doc_slugs = set(_re.findall(r"^\| .+? \| `([a-z][a-z-]*)` \|", cat_doc, _re.M))
assert len(cs.CATEGORIES) == 23, len(cs.CATEGORIES)

# Documentation must not drift from the enforced set.
assert "history" in cs.CATEGORIES
assert cs.FORMATS["documentary"].wps == 2.16, (
    "documentary wps was calibrated from 12 measured episodes (2.08-2.29)"
)
assert doc_slugs == set(cs.CATEGORIES), {
    "doc only": sorted(doc_slugs - set(cs.CATEGORIES)),
    "code only": sorted(set(cs.CATEGORIES) - doc_slugs),
}

# Voices are the same story: documented in tts.md, enforced in the helper.
tts_doc = (skill_root / "references" / "tts.md").read_text(encoding="utf-8")
voices_sentence = (
    _re.search(r"^Zephyr \(Bright\).*$", tts_doc, _re.M | _re.S).group(0).split("\n")[0]
)
doc_voices = set(_re.findall(r"([A-Z][A-Za-z]+) \([A-Za-z-]+\)", voices_sentence))
assert doc_voices == cs.VOICES, {
    "doc only": sorted(doc_voices - cs.VOICES),
    "code only": sorted(cs.VOICES - doc_voices),
}

# Title slugs decide a folder name, so the rule is checked, not trusted.
assert cs.slug_errors("the-well-that-dried") == []
assert cs.slug_errors("Zombie di Kos") != []
assert cs.slug_errors("a-b-c-d-e-f-g") != []
assert cs.slug_errors("zombie--kos") != []
assert cs.slug_errors("zombie_di_kos") != []

# The voice tables in SKILL.md are a recommendation surface, not the whitelist,
# but a name that does not exist there would send the user to a rejected voice.
skill_doc = (skill_root / "SKILL.md").read_text(encoding="utf-8")
assert "1,4,7" in skill_doc, "the subset reply must be offered"
assert "atau ketik `semua`" in skill_doc, "the whole-list reply must be offered"
assert "not by a fixed ten" in skill_doc, "the idea count must follow the topic"
assert "gives 10 title ideas" not in skill_doc, "the fixed-ten claim must stay gone"
voice_start = skill_doc.index("## Voice and style pick")
voice_block = skill_doc[voice_start : skill_doc.index("## ", voice_start + 10)]
named = set(_re.findall(r"\b(" + "|".join(cs.VOICES) + r")\b", voice_block))
assert named, "no voices found in the SKILL.md tables"
assert named <= cs.VOICES

print(
    f"ok: {len(cs.FORMATS)} formats, {len(cs.CATEGORIES)} categories, "
    f"{len(cs.MODES)} modes, {len(cs.VOCAL_TAGS)} tags"
)
