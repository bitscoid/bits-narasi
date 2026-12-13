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

Requirements: `pip install "google-genai>=3.0"` (tested on 3.9.0), and `GEMINI_API_KEY` in the environment. `ffprobe` (from ffmpeg) is optional but enables the real-duration check.

One episode = one request, because the mode ceiling (300 s) sits far below the model's ~655 s truncation point. No chunking, no joining, no `ffmpeg -f concat`.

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

The helper then does four things a naive sample does not:

1. Reads `narrator-script.txt` as the transcript. An empty placeholder produces silence or garbage.
2. Refuses to run when the word count exceeds the mode ceiling, before spending a daily request. The model truncates silently, so a 10-minute script returns a short WAV with no error.
3. Sends the voice and style through the schema the server actually accepts.
4. Measures the produced WAV with `ffprobe` and prints real seconds next to the estimate. This is the only closed loop in the skill: manual paste cannot verify duration at all.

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

API is the default. The helper checks the key first, then walks the model chain, then reports the exact reason when it cannot produce audio. Never install packages or fetch keys on the user's behalf.
