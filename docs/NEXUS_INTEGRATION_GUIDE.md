# Nexus AI Integration Guide

## 1. Exclusive Gateway Architecture

CareerBridge routes **100% of AI inference** exclusively through the organization's configured **Nexus AI Gateway** (`https://nexusapi.navigatelabs.ai`) via [`backend/app/services/nexus_ai.py`](../backend/app/services/nexus_ai.py). No direct third-party AI SDKs or provider keys are used anywhere in the codebase.

## 2. Live Capability Verification Results (`2026-12-01`)

Before selecting model identifiers, all models listed by `GET /v1/models` on the configured Nexus gateway (`17` models total) were probed for actual modality support:

| Capability | Verified Model | Fallback Model | Endpoint | Observed Status |
|---|---|---|---|---|
| **Text & Strict JSON** | `gpt-6-luna` | `claude-haiku-5-5` | `/v1/chat/completions` | Verified (`HTTP 200`, valid JSON) |
| **Long Document (`25k+` chars)** | `gpt-6-luna` | `claude-haiku-5-5` | `/v1/chat/completions` | Verified (`HTTP 200`, accurate extraction) |
| **Image Understanding (Vision)** | `gpt-5.6-luna` | `claude-haiku-5-5`, `gemma-4-e2b` | `/v1/chat/completions` | Verified (`HTTP 200`, visual inspection) |
| **Audio Transcription (STT)** | `whisper-1` | — | `/v1/audio/transcriptions` | Verified (`HTTP 200`, transcript JSON) |
| **Audio Generation (TTS)** | `polly-standard` | — | `/v1/audio/speech` | Verified (`HTTP 200`, `audio/mpeg`) |

### Observed Gateway Limitations (Documented — Never Assumed)
- `gemini-3.1-flash-lite`, `gemini-3.1-flash-tts-preview`, and `gemini-3.1-flash-lite-image` currently return `HTTP 402` (*prepayment credits depleted on upstream AI Studio account*) and are therefore NOT selected as primary models.
- `tts-1` and `text-embedding-3-small` return `HTTP 403` (*model not authorized for key*); `polly-standard` is used for TTS, and deterministic token/artifact matching is used alongside LLM verification instead of restricted embedding models.
- `gpt-5-nano` consumes small `max_tokens` budgets on internal reasoning tokens and returns empty `content` if `max_tokens` is low; `gpt-6-luna` and `claude-haiku-5-5` are configured instead.

## 3. Configuration (`.env`)

Never commit `.env` or API keys to Git. Copy `.env.example` to `.env`:

```env
AI_PROVIDER_MODE=nexus
NEXUS_API_KEY=<your-authorized-nexus-key>
NEXUS_BASE_URL=https://nexusapi.navigatelabs.ai
NEXUS_COMPLETIONS_PATH=/v1/chat/completions
NEXUS_TRANSCRIPTIONS_PATH=/v1/audio/transcriptions
NEXUS_TTS_PATH=/v1/audio/speech
NEXUS_MODEL_TEXT=gpt-6-luna
NEXUS_MODEL_TEXT_FALLBACK=claude-haiku-5-5
NEXUS_MODEL_VISION=gpt-5.6-luna
NEXUS_MODEL_VISION_FALLBACK=claude-haiku-5-5
NEXUS_MODEL_TRANSCRIBE=whisper-1
NEXUS_MODEL_TTS=polly-standard
```

- `AI_PROVIDER_MODE=nexus`: Enforces live Nexus calls and raises `NexusProviderError` (`HTTP 502`) on failure.
- `AI_PROVIDER_MODE=mock`: Explicit isolated mode for offline unit testing (`is_mock=true`).

## 4. Runtime Verification

- Use **Trust, Bias & Data → Run Live Nexus Capability Probe** (`POST /api/v1/system/nexus/probe`) in the UI, or run:
  ```powershell
  $env:PYTHONPATH='backend'
  python -m pytest tests\test_careerbridge.py -m live_nexus -v
  ```
