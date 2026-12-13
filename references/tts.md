# TTS delivery: manual or API

Both paths write the same `narrator-script.txt`. They differ only in how the audio is produced.

**Default: API.** Do not ask which path. Only switch to manual when the API cannot run: no `GEMINI_API_KEY`, or both models return `429`. Say which one happened in one line, then continue on the manual path.

The helper handles the fallback chain itself:

1. Try `gemini-3.8-flash-tts`.
2. If `429`, try `gemini-3.8-flash-lite-tts`.
3. If both are out, stop and tell the user to switch to manual AI Studio (separate quota).
4. If `GEMINI_API_KEY` is unset, stop and print setup steps; never fall back silently.

## Manual (AI Studio web)

For users without a `GEMINI_API_KEY`, or auditioning voices by ear.

- Split the episode into `tts/part-NN.txt` chunks on the format's range.
- Paste each chunk into AI Studio Generate speech, set the Style field from the episode's style string, download the WAV.
- Join the WAVs with an editor or `ffmpeg -f concat`.
- The user does the joining; the skill only supplies chunks and the style string.

Output:

```
ep01/narrator-script.txt
ep01/tts/part-01.txt
ep01/tts/part-02.txt
```

## API (`google-genai`)

For series work, and the only path that can verify real audio length.

Requirements: `google-genai>=3.0`, a `GEMINI_API_KEY`, and `ffprobe`. Nothing to install by hand: the helper creates a skill-local `.venv` and installs the SDK on first run, then re-executes itself, and installs `ffmpeg` through the system package manager when `ffprobe` is missing.

Key lookup order, first match wins: the environment, `./.env`, `~/.config/bits-narasi/.env`, `~/.env`. If none is found on an interactive terminal the helper asks for one and saves it mode 600; `python scripts/setup.py --key AQ....` does the same non-interactively.

One episode = one request. The `long` ceiling of 2400 s stays inside both the 8192-token input limit and the length that came back complete in testing, so there is no chunking, no joining, no `ffmpeg -f concat`.

Run:

```
python scripts/tts_generate.py <episode-dir> --format <slug> --mode <short|long> --voice <Voice> --style "<style string>"
```

Verified request shape. The SDK type hints suggest the wrong nesting; this is what the server accepts (source: ai.google.dev/gemini-api/docs/interactions/speech-generation):

```python
client.interactions.create(
    model="gemini-3.8-flash-tts",
    input=[{
        "type": "user_input",
        "content": [{
            "type": "text",
            "text": script,
            "annotations": [{"type": "speech_metadata", "style": "whispered urgently"}],
        }],
    }],
    response_format={"type": "audio"},
    generation_config={"speech_config": [{"voice": "Kore"}]},
)
```

Three details that cause every "Unknown parameter" error:

- `input` text must be wrapped in a `user_input` block with a `content` list. A bare `{"type": "text"}` list is rejected.
- `speech_config` is an **array** of `{voice}` for single-speaker. Multi-speaker switches to an object: `{"speakers": [{"speaker": "Joe", "voice": "Puck"}]}`. A flat `{voice}` or the older `voice_config.prebuilt_voice_config` fails.
- Style goes in `annotations` **inside the text block**, not at the top level. Top-level `annotations` fails.

Audio: unary requests return a complete WAV (`audio/wav`, 24 kHz mono 16-bit) in `interaction.output_audio.data` (SDK) or `steps[].content[].data` (raw REST). No header to add.

Rate limit: measured directly, not from docs (the rate-limit page has no TTS table).

- The free tier allows **10 requests per day per model**. Proven by the `429` body: `limit: 10 requests per day on Free Tier`, then a different model (`gemini-3.8-flash-lite-tts`) still returned HTTP 200 with audio right after `gemini-3.8-flash-tts` was exhausted. So the budget is per model, not shared across all TTS models.
- The budget is per project, not per API key (docs, rate-limits). Two keys in the same project share one allowance. RPD resets at midnight Pacific.
- The web UI (AI Studio Generate speech) is a **separate quota** from the API. Docs: "Google AI plans for AI Studio are separate from Gemini API usage tiers, which govern API rate limits and spend caps," and "Your AI Studio subscription quota applies inside the Google AI Studio web interface." So exhausting the API's 10/day does not block manual pasting in the browser, and vice versa.
- The helper disables SDK auto-retry so a `429` fails fast with the reset time instead of hanging in backoff.

Sustained style is supported on the API path via `--style` (sent as `speech_metadata.style`).

### Curl (hits the endpoint directly)

Useful to debug without the SDK, or on a machine without Python:

```sh
curl -X POST "https://generativelanguage.googleapis.com/v1beta/interactions" \
  -H "x-goog-api-key: $GEMINI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gemini-3.8-flash-tts",
    "input": [{"type": "user_input", "content": [{
      "type": "text",
      "text": "Have a wonderful day!",
      "annotations": [{"type": "speech_metadata", "style": "cheerful and friendly"}]
    }]}],
    "response_format": {"type": "audio"},
    "generation_config": {"speech_config": [{"voice": "Kore"}]}
  }' | jq -r '[.steps[] | select(.type=="model_output") | .content[] | select(.type=="audio")] | last | .data' | base64 --decode > out.wav
```

The `jq` filter is the part most people get wrong: the audio is the last `audio` block inside `steps[].content[]`, not `candidates[]` and not `outputs[]`.

The helper then does five things a naive sample does not:

1. Reads `narrator-script.txt` as the transcript. An empty placeholder produces silence or garbage.
2. Refuses to run when the word count exceeds the mode ceiling or the input token budget, before spending a daily request.
3. Sends the voice and style through the schema the server actually accepts.
4. Measures the produced WAV with `ffprobe` and prints real seconds next to the estimate.
5. Compares the spoken rate against the format's `wps`. A silent truncation returns HTTP 200 with no stop reason, so a file that lost its tail speaks measurably faster than the script implies (`<format wps> × 1.35` is the threshold). It then prints `SUSPECT: audio looks truncated` and exits 1 instead of handing over a broken file.

## How long one request can be (measured)

Official limits, from the model page: input **8,192** tokens, output 16,384 tokens, audio billed at 25 tokens per second. The output number is not the real audio cap: a 2471 s file came back complete, which would be 61,775 audio tokens.

Measured on `gemini-3.8-flash-tts`, voice Kore, Indonesian text, duration read with `ffprobe`:

| Target | Words | Latency | Real audio | words/s |
|---|---|---|---|---|
| 300 s | 810 | 46 s | 318.5 s | 2.54 |
| 600 s | 1566 | 74 s | 638.3 s | 2.45 |
| 900 s | 2376 | 118 s | 1169.7 s | 2.03 |
| 1200 s | 3132 | 122-175 s | 1362.9-1439.8 s | 2.30 |
| 2400 s | 6264 | 174 s | 2471.1 s | 2.53 |

No request timed out. Latency scales roughly linearly: about 174 s of generation for 41 minutes of audio.

One failure to know about: `gemini-3.8-flash-lite-tts` returned 879.7 s from the same 3132-word script, HTTP 200, no error. That is 3.56 words/s, which is impossible for narration, so the tail was cut silently. The same request on `flash-tts` was complete. The truncation is neither documented nor signalled, which is why the helper checks the rate.

Consequences for the skill:

- **2400 s is the `long` ceiling.** Above it the 8,192-token input limit binds first anyway.
- **5,688 words is the hard input budget** (8192 / 1.44 tokens per Indonesian word). At 2.4 wps that is 2370 s, so an `audiobook` episode hits the token budget slightly before the clock.
- Keep one request per minute: the free tier also enforces 10,000 input tokens per minute.

## Calibrating a format's `wps`

The defaults in `FORMATS` are conservative guesses. A real series is the best calibration data there is: twelve `documentary` episodes at voice Schedar measured 2.08-2.29 words/s, mean 2.16, so `documentary` was lowered from 2.3 to 2.16. That moved the 60 s ceiling from 138 words to 130, which changes whether a short episode passes.

Recalibrate when you have five or more measured episodes of the same format and voice: run `--series`, divide total words by total real seconds, and update the format row if the gap is above 5%.

Output:

```
ep01/narrator-script.txt
ep01/tts/ep01.wav
```

## Prebuilt voices (30)

Use only these names; anything else is rejected or silently falls back. Grouped by the character the model documents:

Zephyr (Bright), Puck (Upbeat), Charon (Informative), Kore (Firm), Fenrir (Excitable), Leda (Youthful), Orus (Firm), Aoede (Breezy), Callirrhoe (Easy-going), Autonoe (Bright), Enceladus (Breathy), Iapetus (Clear), Umbriel (Easy-going), Algieba (Smooth), Despina (Smooth), Erinome (Clear), Algenib (Gravelly), Rasalgethi (Informative), Laomedeia (Upbeat), Achernar (Soft), Alnilam (Firm), Schedar (Even), Gacrux (Mature), Pulcherrima (Forward), Achird (Friendly), Zubenelgenubi (Casual), Vindemiatrix (Gentle), Sadachbia (Lively), Sadaltager (Knowledgeable), Sulafat (Warm).

For a broader set, the Extended Voice Library adds hundreds more via `client.voices.list()` or `GET /v1beta/voices`, filterable by language, accent, gender, pitch, persona (for example `Narrator`), and context (`Audiobook`, `Conversational`, `News`).

## Cost (from the official pricing page)

Free tier: free of charge for `gemini-3.8-flash-tts` and `gemini-3.8-flash-lite-tts`.

Paid, per 1M tokens, through 2026-12-31 (doubles 2027-01-01):

| Model | Input (text) | Output (audio) |
|---|---|---|
| `gemini-3.8-flash-tts` | $0.50 | $9.00 |
| `gemini-3.8-flash-lite-tts` | $0.50 | $6.00 |

Audio is billed at 25 tokens per second, so `gemini-3.8-flash-tts` costs about **$0.00225 per 10 s** of narration (roughly $0.014 per minute) at 2026 rates. A 5-minute episode is about $0.07.

Use `gemini-3.8-flash-lite-tts` (`--model` in the helper) for bulk drafts and `gemini-3.8-flash-tts` for the final take, since both share the same request schema.

## When manual is the only option

| Situation | Path |
|---|---|
| Default, key available | API with fallback (flash-tts → flash-lite-tts) |
| Both models return 429 today | manual AI Studio (separate quota) |
| No `GEMINI_API_KEY`, or no Python | manual AI Studio |
| Voice audition, first time with this voice | manual |

API is the default. The helper checks the key first, then walks the model chain, then reports the exact reason when it cannot produce audio. It provisions itself: it installs `google-genai` into a skill-local `.venv`, installs `ffmpeg` through the system package manager, and asks for a missing key on an interactive terminal. It never installs anything without a package manager or a TTY; in those cases it reports and falls back to manual.
