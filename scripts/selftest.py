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

errs, _ = cs.check_chunk("ends mid sentence", cs.FORMATS["caption"])
assert any("mid-sentence" in e for e in errs), errs

errs, _ = cs.check_chunk("Short. Done.", cs.FORMATS["caption"])
assert not errs, errs

print(
    f"ok: {len(cs.FORMATS)} formats, {len(cs.MODES)} modes, {len(cs.VOCAL_TAGS)} tags"
)
