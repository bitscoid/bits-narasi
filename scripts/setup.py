#!/usr/bin/env python3
"""One-shot environment setup and readiness check for bits-narasi.

Run before the first API generation, or let `tts_generate.py` do it implicitly.
It checks and, where possible, fixes:

  - Python 3.10+
  - google-genai in a skill-local .venv, created and installed on demand
  - ffmpeg/ffprobe via the machine's package manager, for real duration checks
  - GEMINI_API_KEY, from the environment or a .env file, or asked for on a TTY

Usage:
  python scripts/setup.py                    # check and fix what it can
  python scripts/setup.py --key AQ....       # also save the key, mode 600
  python scripts/setup.py --ask              # prompt for the key if missing
  python scripts/setup.py --check            # report only, change nothing
  python scripts/setup.py --no-install       # never install packages
Exit: 0 ready, 1 something is still missing.
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import runtime  # noqa: E402


def ask_key() -> str | None:
    """Prompt for a key on a terminal. Returns None when not interactive."""
    if not sys.stdin.isatty():
        return None
    print(
        "GEMINI_API_KEY is missing. Create one at "
        "https://aistudio.google.com/api-keys\n"
        "It is stored in ~/.config/bits-narasi/.env (mode 600). "
        "Press Enter to skip and use the manual AI Studio path."
    )
    try:
        typed = input("GEMINI_API_KEY: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    return typed or None


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--key", help="save this GEMINI_API_KEY for later runs")
    ap.add_argument(
        "--ask", action="store_true", help="prompt for the key if it is missing"
    )
    ap.add_argument("--check", action="store_true", help="report only, do not fix")
    ap.add_argument(
        "--no-install", action="store_true", help="never install system packages"
    )
    args = ap.parse_args()

    ok = True

    if sys.version_info < (3, 10):
        print(f"FAIL python {sys.version.split()[0]}, need 3.10+")
        return 1
    print(f"ok   python {sys.version.split()[0]}")

    # --- SDK -----------------------------------------------------------------
    if args.check:
        try:
            import google.genai as genai  # noqa: F401

            print(f"ok   google-genai {genai.__version__}")
        except ImportError:
            print(f"none google-genai (would install into {runtime.VENV})")
            ok = False
    else:
        runtime.ensure_genai()
        try:
            import google.genai as genai

            print(f"ok   google-genai {genai.__version__}")
        except ImportError:
            print("FAIL google-genai is not importable even after install")
            ok = False

    # --- ffmpeg / ffprobe ----------------------------------------------------
    if runtime.have_ffprobe():
        print("ok   ffprobe (real duration + truncation checks enabled)")
    elif args.check or args.no_install:
        print("warn ffprobe missing: duration is estimated, truncation unchecked")
        plan = runtime.ffmpeg_install_plan()
        hint = " ".join(plan[1]) if plan else "install ffmpeg for your OS"
        print(f"     would run: {hint}")
    else:
        print("setup: installing ffmpeg (provides ffprobe)")
        done, detail = runtime.ensure_ffprobe()
        if done:
            print(f"ok   ffprobe {detail}")
        else:
            print(f"warn ffprobe unavailable: {detail}")
            print("     duration is estimated and truncation is not checked")

    # --- key -----------------------------------------------------------------
    if args.key and not args.check:
        saved = runtime.save_key(args.key.strip())
        print(f"ok   key saved to {saved} (mode 600)")
        os.environ.setdefault("GEMINI_API_KEY", args.key.strip())

    key, source = runtime.find_key()
    if key:
        print(f"ok   GEMINI_API_KEY found in {source} ({len(key)} chars)")
    elif args.check:
        print("FAIL GEMINI_API_KEY not found")
        ok = False
    else:
        if args.ask or sys.stdin.isatty():
            typed = ask_key()
            if typed:
                saved = runtime.save_key(typed)
                runtime.export_key()
                print(f"ok   key saved to {saved} (mode 600)")
                key, source = runtime.find_key()
            else:
                print("none key skipped; manual AI Studio path still works")
        if not key:
            print("FAIL GEMINI_API_KEY not found")
            print("     python scripts/setup.py --key AQ....   or export it")
            print("     manual AI Studio paste works without a key")
            ok = False

    print("\nREADY" if ok else "\nNOT READY")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
