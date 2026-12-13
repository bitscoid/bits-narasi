#!/usr/bin/env python3
"""One-shot environment setup and readiness check for bits-narasi.

Run this before the first API generation, or let `tts_generate.py` call it
implicitly (it calls `runtime.ensure_genai()` and `runtime.export_key()`).

It checks and, where possible, fixes:
  - Python version (needs 3.10+)
  - google-genai in a skill-local .venv (created and installed on demand)
  - ffprobe for real duration measurement (reported only, never installed
    because that needs root)
  - GEMINI_API_KEY, from the environment or a .env file

Usage:
  python scripts/setup.py                 # check and fix what it can
  python scripts/setup.py --key AQ....    # also save the key for later runs
  python scripts/setup.py --check         # report only, change nothing
Exit: 0 ready, 1 something is still missing.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import runtime  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--key", help="save this GEMINI_API_KEY for later runs")
    ap.add_argument("--check", action="store_true", help="report only, do not fix")
    args = ap.parse_args()

    ok = True

    if sys.version_info < (3, 10):
        print(f"FAIL python {sys.version.split()[0]}, need 3.10+")
        return 1
    print(f"ok   python {sys.version.split()[0]}")

    saved_source = None
    if args.key:
        if args.check:
            print("skip --key with --check")
        else:
            saved = runtime.save_key(args.key.strip())
            print(f"ok   key saved to {saved} (mode 600)")
            os.environ.setdefault("GEMINI_API_KEY", args.key.strip())
            saved_source = f"saved file {saved}"

    if args.check:
        try:
            import google.genai as genai  # noqa: F401

            print(f"ok   google-genai {genai.__version__}")
        except ImportError:
            print(f"none google-genai (would install into {runtime.VENV})")
    else:
        runtime.ensure_genai()
        try:
            import google.genai as genai

            print(f"ok   google-genai {genai.__version__}")
        except ImportError:
            print("FAIL google-genai is not importable even after install")
            ok = False

    if runtime.have_ffprobe():
        print("ok   ffprobe (real duration check enabled)")
    else:
        print("warn ffprobe missing: duration is estimated, truncation not checked")
        print("     install with: apt install ffmpeg  (or brew install ffmpeg)")

    key, source = runtime.find_key()
    if key is None and saved_source:
        key, source = os.environ.get("GEMINI_API_KEY", ""), saved_source
    if key:
        print(f"ok   GEMINI_API_KEY found in {source} ({len(key)} chars)")
    else:
        print("FAIL GEMINI_API_KEY not found")
        print("     get one at https://aistudio.google.com/api-keys, then")
        print(
            "     python scripts/setup.py --key AQ....   or export GEMINI_API_KEY=..."
        )
        print("     manual AI Studio paste still works without a key")
        ok = False

    print("\nREADY" if ok else "\nNOT READY")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
