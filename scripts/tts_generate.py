#!/usr/bin/env python3
"""Generate one episode's narration with Gemini 3.8 Flash TTS via the API.

Default behavior: try `gemini-3.8-flash-tts`, fall back to
`gemini-3.8-flash-lite-tts` when the first is rate limited, then stop and tell
the user to switch to the manual AI Studio path. Pass --model to force one.

One episode is one request. The mode ceiling (short 60 s, long 2400 s) stays
inside both the model's input limit and the length that came back complete in
testing, so there is no chunking and no audio joining.

Refuses to spend quota on a script that already exceeds the ceiling or the
input token budget. Measures the produced WAV with ffprobe, reports real seconds
next to the estimate, and exits 1 when the spoken rate says the tail was cut
silently.

Self-bootstraps the skill-local SDK and installs ffmpeg/ffprobe through an available system package manager when needed. It reads GEMINI_API_KEY from the environment or supported .env files, and asks on an interactive terminal when none is found. Non-interactive runs fail clearly instead of blocking.

Usage:
  python tts_generate.py <episode-dir> --format stickman --mode long \
      --voice Charon --style "slow, low, tense narrator"
Exit: 0 written and measured, 1 refused or failed.
"""

import argparse
import base64
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check_script as cs  # noqa: E402
import runtime  # noqa: E402

# Free tier: 10 requests per day per model, verified against the 429 body.
# Try the flagship first, fall back to the lite model, then stop and send the
# user to the manual web path.
FALLBACK_MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")


def _is_rate_limit(detail: str) -> bool:
    lowered = detail.lower()
    return "429" in detail or "rate limit" in lowered or "too_many_requests" in lowered


def _extract_audio(interaction) -> tuple[bytearray, str]:
    """Pull audio out of an interaction.

    The SDK exposes output_audio on the whole interaction; raw REST keeps the
    base64 blobs in steps[].content[].data. Unary requests return a full WAV.
    """
    audio = bytearray()
    mime = ""
    out_audio = getattr(interaction, "output_audio", None)
    if out_audio is not None and getattr(out_audio, "data", None):
        data = out_audio.data
        audio.extend(base64.b64decode(data) if isinstance(data, str) else data)
        mime = getattr(out_audio, "mime_type", "") or mime
        return audio, mime
    for step in getattr(interaction, "steps", None) or []:
        for content in getattr(step, "content", None) or []:
            data = getattr(content, "data", None)
            if not data:
                continue
            if isinstance(data, str):
                data = base64.b64decode(data)
            audio.extend(data)
            mime = getattr(content, "mime_type", "") or mime
    return audio, mime


def script_text(episode: Path) -> str:
    f = episode / "narrator-script.txt"
    if not f.is_file():
        sys.exit(f"FAIL: missing {f}")
    text = f.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
    if not text:
        sys.exit(f"FAIL: {f} is empty")
    errors = cs.clean_text_errors(text)
    if errors:
        for e in errors:
            print("FAIL: " + e)
        sys.exit("FAIL: fix the script before spending quota")
    return text


def seconds_estimate(text: str, wps: float) -> float:
    return cs.count_words(cs.TAG.sub(" ", text)) / wps


def probe_seconds(path: Path) -> float | None:
    ffprobe = runtime.ffprobe_path()
    if ffprobe is None:
        return None
    out = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    try:
        return float(out.stdout.strip())
    except ValueError:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "episode",
        type=Path,
        help="episode folder holding narrator-script.txt; any name works, the "
        "WAV is named after it",
    )
    ap.add_argument("--format", default=cs.DEFAULT_FORMAT, choices=sorted(cs.FORMATS))
    ap.add_argument("--mode", default=cs.DEFAULT_MODE, choices=sorted(cs.MODES))
    ap.add_argument(
        "--category",
        choices=sorted(cs.CATEGORIES),
        help="category slug, for the record",
    )
    ap.add_argument(
        "--voice",
        default=cs.DEFAULT_VOICE,
        choices=sorted(cs.VOICES),
        help=f"prebuilt voice (default {cs.DEFAULT_VOICE}); see references/tts.md",
    )
    ap.add_argument(
        "--model",
        default=None,
        choices=["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"],
        help="force one model; default tries flash-tts then falls back to flash-lite-tts",
    )
    ap.add_argument("--style", default="", help="speech_metadata.style, sustained tone")
    ap.add_argument("--wps", type=float, help="override words/sec for the estimate")
    ap.add_argument(
        "--save-key",
        help="store this GEMINI_API_KEY in ~/.config/bits-narasi/.env, then use it",
    )
    ap.add_argument(
        "--no-ask", action="store_true", help="never prompt for the key, just fail"
    )
    ap.add_argument(
        "--no-install",
        action="store_true",
        help="never install packages such as ffmpeg",
    )
    ap.add_argument(
        "--out", type=Path, help="output WAV, default <episode>/tts/epNN.wav"
    )
    args = ap.parse_args()

    fmt = cs.FORMATS[args.format]
    text = script_text(args.episode)

    est = seconds_estimate(text, args.wps or fmt.wps)
    ceiling = cs.MODES[args.mode]
    if est > ceiling:
        sys.exit(
            f"FAIL: ~{est:.0f} s at {args.wps or fmt.wps} wps, over the {args.mode} "
            f"ceiling of {ceiling} s. Split the script, do not send it."
        )

    words = cs.count_words(cs.TAG.sub(" ", text))
    if words > cs.INPUT_WORD_LIMIT:
        sys.exit(
            f"FAIL: {words} words, over the {cs.INPUT_WORD_LIMIT}-word input "
            f"budget (about {cs.INPUT_TOKEN_LIMIT} tokens, the model's hard "
            f"input limit). {est:.0f} s at this pace would also overflow. "
            f"Split the script into two episodes, do not send it."
        )

    if args.save_key:
        saved = runtime.save_key(args.save_key.strip())
        print(f"note: key saved to {saved} (mode 600)", file=sys.stderr)

    # Setup runs itself: install the SDK into the skill venv if missing, then
    # look for the key in the environment and the usual .env files.
    runtime.ensure_genai()
    from google import genai
    from google.genai import types

    key_source = runtime.export_key()
    if key_source is None:
        # Interactive runs can supply the key directly and keep it for later
        # episodes. Non-interactive runs must not block, so they fail clearly.
        if sys.stdin.isatty() and not args.no_ask:
            print(
                "GEMINI_API_KEY is missing. Create one at "
                "https://aistudio.google.com/api-keys",
                file=sys.stderr,
            )
            try:
                typed = input("GEMINI_API_KEY (Enter to skip): ").strip()
            except (EOFError, KeyboardInterrupt):
                typed = ""
            if typed:
                saved = runtime.save_key(typed)
                print(f"note: key saved to {saved} (mode 600)", file=sys.stderr)
                runtime.export_key()
                key_source = f"saved file {saved}"
    if key_source is None:
        sys.exit(
            "FAIL: GEMINI_API_KEY not found in the environment or any .env "
            "file, so the API path cannot run.\n"
            "Setup:\n"
            "  1. Create a key at https://aistudio.google.com/api-keys\n"
            "  2. python scripts/setup.py --key AQ....   (saves it once)\n"
            "     or export GEMINI_API_KEY='...'          (this shell only)\n"
            "  3. run: python scripts/setup.py           (checks tooling)\n"
            "With no key, use the manual AI Studio path; see references/tts.md."
        )
    print(f"key: {key_source}", file=sys.stderr)

    # ffprobe is optional but it is the only way to prove the audio is complete.
    if not runtime.have_ffprobe() and not args.no_install:
        print("setup: ffprobe missing, trying to install ffmpeg", file=sys.stderr)
        done, detail = runtime.ensure_ffprobe()
        print(
            f"setup: ffprobe {detail}"
            if done
            else f"setup: ffprobe unavailable ({detail})",
            file=sys.stderr,
        )

    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(
            api_version="v1beta",
            # No silent retry: a 429 should fail fast with the reset hint, not
            # hang for minutes in exponential backoff.
            retry_options=types.HttpRetryOptions(attempts=0),
            timeout=180_000,
        ),
    )

    # Verified request shape (ai.google.dev/gemini-api/docs/interactions/
    # speech-generation, and confirmed live). Two details the SDK type hints
    # get wrong: input text must be wrapped in a user_input block, and
    # speech_config is an array of {voice} for single-speaker.
    text_block = {"type": "text", "text": text}
    if args.style:
        text_block["annotations"] = [{"type": "speech_metadata", "style": args.style}]

    models = [args.model] if args.model else list(FALLBACK_MODELS)
    audio = bytearray()
    mime = "audio/wav"
    used = None
    exhausted = []

    for model in models:
        try:
            interaction = client.interactions.create(
                model=model,
                input=[{"type": "user_input", "content": [text_block]}],
                response_format={"type": "audio"},
                generation_config={"speech_config": [{"voice": args.voice}]},
            )
        except Exception as exc:
            detail = str(exc)
            if _is_rate_limit(detail):
                exhausted.append(model)
                continue
            # Schema, voice, or auth error: the fallback would fail the same way,
            # so stop instead of spending another request.
            sys.exit(f"FAIL: request rejected on {model}:\n{detail[:600]}")

        data, got_mime = _extract_audio(interaction)
        if not data:
            exhausted.append(model)
            continue

        audio = data
        mime = got_mime or mime
        used = model
        break

    if used is None:
        sys.exit(
            "FAIL: every TTS model is out of quota for today "
            f"({', '.join(exhausted) or 'no model available'}).\n"
            "Tried: " + ", ".join(models) + ".\n"
            "The free tier allows 10 requests per day per model; it resets at "
            "midnight Pacific.\n"
            "Next step: switch this episode to the manual AI Studio path "
            "(see references/tts.md). The web UI has a separate quota, so it "
            "still works while the API is exhausted."
        )

    if used != models[0]:
        skipped = ", ".join(m for m in models if m != used)
        print(
            f"note: {skipped} did not produce audio (quota or empty "
            f"response), fell back to {used}",
            file=sys.stderr,
        )

    out = args.out or (args.episode / "tts" / f"{args.episode.name}.wav")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(_as_wav(bytes(audio), mime))

    real = probe_seconds(out)
    print(f"OK: {out} ({len(audio)} bytes)")
    print(f"model: {used}")
    print(
        f"estimate: ~{est:.0f} s (ceiling {ceiling} s, "
        f"{words}/{cs.INPUT_WORD_LIMIT} words)"
    )
    if real is None:
        print("real: unknown, ffprobe missing; verify by listening")
        return 0
    status = "within" if real <= ceiling else "OVER the ceiling"
    print(f"real: {real:.1f} s, {status}; re-split if over")
    cut = cs.truncation_error(words, real, args.wps or fmt.wps)
    if cut:
        print(f"SUSPECT: {cut}")
        print(
            "next: lower the length for this voice, or re-run. Do not ship this file."
        )
        return 1
    return 0


def _as_wav(data: bytes, mime: str) -> bytes:
    """Wrap raw PCM in a WAV header; pass through if already WAV."""
    if "wav" in mime.lower() or data[:4] == b"RIFF":
        return data
    rate = 24000
    for part in mime.split(";")[1:]:
        part = part.strip()
        if part.lower().startswith("rate="):
            try:
                rate = int(part.split("=", 1)[1])
            except ValueError:
                pass
    bits = 16
    block = bits // 8
    byte_rate = rate * block
    header = _riff(len(data), rate, byte_rate, block, bits)
    return header + data


def _riff(data_size: int, rate: int, byte_rate: int, block: int, bits: int) -> bytes:
    import struct

    return struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        rate,
        byte_rate,
        block,
        bits,
        b"data",
        data_size,
    )


if __name__ == "__main__":
    sys.exit(main())
