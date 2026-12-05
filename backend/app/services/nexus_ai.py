"""Exclusive Nexus AI Gateway Client for CareerBridge.

All AI inference routes exclusively through Nexus AI:
- Text & Strict JSON generation: configured NEXUS_MODEL_TEXT (verified: gpt-6-luna / claude-haiku-5-5)
- Vision / Screenshot understanding: configured NEXUS_MODEL_VISION (verified: gpt-5.6-luna / claude-haiku-5-5)
- Speech-to-Text transcription: configured NEXUS_MODEL_TRANSCRIBE (verified: whisper-1)
- Text-to-Speech spoken mentor feedback: configured NEXUS_MODEL_TTS (verified: polly-standard)

Never calls third-party provider APIs directly.
Never fabricates candidate evidence or makes hiring decisions.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.core.config import Settings, get_settings


class NexusProviderError(RuntimeError):
    """Raised when Nexus AI fails or a requested modality is unavailable."""


@dataclass
class NexusEnvelope:
    data: Any
    provider_used: str  # "nexus_ai" | "mock_local"
    model: str
    is_mock: bool
    latency_ms: int
    warning: str | None = None


def _strip_code_fences(raw: str) -> str:
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s*```$", "", s)
    return s.strip()


def _extract_json_object(raw: str) -> dict[str, Any]:
    cleaned = _strip_code_fences(raw)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return parsed
    raise json.JSONDecodeError("No valid JSON object found in model output.", cleaned, 0)


class NexusAIClient:
    """Clean, capability-verified Nexus AI provider abstraction."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _headers(self, content_type: str | None = "application/json") -> dict[str, str]:
        hdrs = {
            "Authorization": f"Bearer {self.settings.NEXUS_API_KEY}",
            "User-Agent": "CareerBridge-NexusClient/1.0",
        }
        if content_type:
            hdrs["Content-Type"] = content_type
        return hdrs

    def _url(self, path: str) -> str:
        return f"{self.settings.NEXUS_BASE_URL.rstrip('/')}/{path.lstrip('/')}"

    def _should_use_live(self) -> bool:
        if self.settings.AI_PROVIDER_MODE == "mock":
            return False
        if self.settings.AI_PROVIDER_MODE == "nexus" and not self.settings.nexus_is_configured:
            raise NexusProviderError(
                "AI_PROVIDER_MODE is 'nexus', but NEXUS_API_KEY or NEXUS_BASE_URL is missing."
            )
        return self.settings.nexus_is_configured

    def status_summary(self) -> dict[str, Any]:
        configured = self.settings.nexus_is_configured
        mode = self.settings.AI_PROVIDER_MODE
        active = "nexus_ai" if (mode in ("nexus", "auto") and configured) else "mock_local"
        return {
            "configured": configured,
            "mode_setting": mode,
            "active_provider": active,
            "is_mock": active != "nexus_ai",
            "base_url": self.settings.NEXUS_BASE_URL if active == "nexus_ai" else None,
            "models": {
                "text_json": self.settings.NEXUS_MODEL_TEXT,
                "text_fallback": self.settings.NEXUS_MODEL_TEXT_FALLBACK,
                "vision": self.settings.NEXUS_MODEL_VISION,
                "vision_fallback": self.settings.NEXUS_MODEL_VISION_FALLBACK,
                "transcription": self.settings.NEXUS_MODEL_TRANSCRIBE,
                "tts": self.settings.NEXUS_MODEL_TTS,
            },
            "timeout_seconds": self.settings.NEXUS_TIMEOUT_SECONDS,
            "max_retries": self.settings.NEXUS_MAX_RETRIES,
        }

    def list_available_models(self) -> list[str]:
        if not self._should_use_live():
            return []
        with httpx.Client(timeout=20) as client:
            resp = client.get(self._url("/v1/models"), headers=self._headers(None))
        if resp.status_code != 200:
            raise NexusProviderError(f"Failed to list Nexus models: HTTP {resp.status_code}")
        data = resp.json()
        return [m.get("id", "") for m in data.get("data", []) if m.get("id")]

    def _post_chat_with_retry(
        self,
        *,
        models: list[str],
        messages: list[dict[str, Any]],
        json_mode: bool = True,
        max_tokens: int = 2400,
    ) -> tuple[str, str, int]:
        if not self._should_use_live():
            raise NexusProviderError("Live Nexus AI is disabled or unconfigured.")

        last_exc: Exception | None = None
        t0 = time.perf_counter()

        for model_id in [m for m in models if m]:
            payload: dict[str, Any] = {
                "model": model_id,
                "messages": messages,
                "max_tokens": max_tokens,
            }
            if json_mode:
                payload["response_format"] = {"type": "json_object"}

            for attempt in range(1, self.settings.NEXUS_MAX_RETRIES + 1):
                try:
                    with httpx.Client(timeout=self.settings.NEXUS_TIMEOUT_SECONDS) as client:
                        resp = client.post(
                            self._url(self.settings.NEXUS_COMPLETIONS_PATH),
                            headers=self._headers(),
                            json=payload,
                        )
                    if resp.status_code in (402, 403, 404):
                        last_exc = NexusProviderError(
                            f"Model '{model_id}' unavailable (HTTP {resp.status_code}): {resp.text[:220]}"
                        )
                        break  # Try next fallback model immediately
                    if resp.status_code == 429 or resp.status_code >= 500:
                        last_exc = NexusProviderError(f"Nexus HTTP {resp.status_code}: {resp.text[:220]}")
                        if attempt < self.settings.NEXUS_MAX_RETRIES:
                            time.sleep(min(4.0, 0.75 * (2 ** (attempt - 1))))
                            continue
                        break
                    if resp.status_code >= 400:
                        last_exc = NexusProviderError(f"Nexus HTTP {resp.status_code}: {resp.text[:250]}")
                        break

                    body = resp.json()
                    content = body["choices"][0]["message"]["content"]
                    if not isinstance(content, str) or not content.strip():
                        last_exc = NexusProviderError(f"Model '{model_id}' returned empty content.")
                        if attempt < self.settings.NEXUS_MAX_RETRIES:
                            continue
                        break
                    elapsed_ms = int((time.perf_counter() - t0) * 1000)
                    return content, model_id, elapsed_ms
                except (httpx.TimeoutException, httpx.TransportError, KeyError, IndexError, ValueError) as exc:
                    last_exc = exc
                    if attempt < self.settings.NEXUS_MAX_RETRIES:
                        time.sleep(min(4.0, 0.75 * (2 ** (attempt - 1))))
                        continue
        raise NexusProviderError(f"All configured Nexus models failed: {last_exc}")

    def call_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        max_tokens: int = 2800,
    ) -> NexusEnvelope:
        if not self._should_use_live():
            raise NexusProviderError("Mock mode active; cannot execute live call_json.")

        models = [self.settings.NEXUS_MODEL_TEXT, self.settings.NEXUS_MODEL_TEXT_FALLBACK]
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        raw_text, model_used, latency_ms = self._post_chat_with_retry(
            models=models,
            messages=messages,
            json_mode=True,
            max_tokens=max_tokens,
        )
        try:
            parsed = _extract_json_object(raw_text)
        except json.JSONDecodeError as exc:
            raise NexusProviderError(f"Nexus returned invalid JSON ({model_used}): {exc}") from exc

        return NexusEnvelope(
            data=parsed,
            provider_used="nexus_ai",
            model=model_used,
            is_mock=False,
            latency_ms=latency_ms,
        )

    def analyze_image(self, image_path: Path, prompt: str, *, max_tokens: int = 1600) -> NexusEnvelope:
        """Analyze a screenshot or diagram image via Nexus Vision-capable models."""
        if not self._should_use_live():
            raise NexusProviderError("Live Nexus AI required for image understanding.")

        mime, _ = mimetypes.guess_type(str(image_path))
        if not mime:
            mime = "image/png"
        b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        data_url = f"data:{mime};base64,{b64}"

        models = [self.settings.NEXUS_MODEL_VISION, self.settings.NEXUS_MODEL_VISION_FALLBACK]
        messages = [
            {
                "role": "system",
                "content": (
                    "You are an objective technical evidence inspector. Describe ONLY what is directly "
                    "visible in the submitted screenshot/diagram. Never invent metrics, code, or features not visible. "
                    "Return valid JSON with keys: summary, visible_technologies (array), visible_artifacts (array), "
                    "evidence_observations (array of concise facts), limitations (string)."
                ),
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            },
        ]
        raw_text, model_used, latency_ms = self._post_chat_with_retry(
            models=models,
            messages=messages,
            json_mode=False,  # Some vision routes disallow response_format; parse JSON robustly
            max_tokens=max_tokens,
        )
        try:
            parsed = _extract_json_object(raw_text)
        except json.JSONDecodeError:
            parsed = {
                "summary": raw_text.strip(),
                "visible_technologies": [],
                "visible_artifacts": [],
                "evidence_observations": [raw_text.strip()],
                "limitations": "Model returned unstructured observation text; inspect raw summary.",
            }
        return NexusEnvelope(
            data=parsed,
            provider_used="nexus_ai",
            model=model_used,
            is_mock=False,
            latency_ms=latency_ms,
        )

    def transcribe_audio(self, audio_path: Path) -> NexusEnvelope:
        """Transcribe browser-recorded or uploaded audio using Nexus whisper-1."""
        if not self._should_use_live():
            raise NexusProviderError("Live Nexus AI required for audio transcription.")

        t0 = time.perf_counter()
        mime, _ = mimetypes.guess_type(str(audio_path))
        mime = mime or "audio/wav"
        url = self._url(self.settings.NEXUS_TRANSCRIPTIONS_PATH)

        last_exc: Exception | None = None
        for attempt in range(1, self.settings.NEXUS_MAX_RETRIES + 1):
            try:
                with audio_path.open("rb") as fh:
                    files = {"file": (audio_path.name, fh, mime)}
                    data = {"model": self.settings.NEXUS_MODEL_TRANSCRIBE}
                    with httpx.Client(timeout=self.settings.NEXUS_TIMEOUT_SECONDS) as client:
                        resp = client.post(
                            url,
                            headers=self._headers(None),
                            data=data,
                            files=files,
                        )
                if resp.status_code in (402, 403, 404):
                    raise NexusProviderError(
                        f"Audio transcription model '{self.settings.NEXUS_MODEL_TRANSCRIBE}' unavailable: HTTP {resp.status_code}"
                    )
                if resp.status_code == 429 or resp.status_code >= 500:
                    last_exc = NexusProviderError(f"Nexus STT HTTP {resp.status_code}: {resp.text[:200]}")
                    if attempt < self.settings.NEXUS_MAX_RETRIES:
                        time.sleep(min(4.0, 0.75 * (2 ** (attempt - 1))))
                        continue
                    raise last_exc
                if resp.status_code >= 400:
                    raise NexusProviderError(f"Nexus STT error HTTP {resp.status_code}: {resp.text[:250]}")

                body = resp.json()
                text = (body.get("text") or "").strip()
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                return NexusEnvelope(
                    data={
                        "text": text,
                        "language": body.get("language"),
                        "duration": body.get("duration"),
                        "segments": body.get("segments") or [],
                    },
                    provider_used="nexus_ai",
                    model=self.settings.NEXUS_MODEL_TRANSCRIBE,
                    is_mock=False,
                    latency_ms=elapsed_ms,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < self.settings.NEXUS_MAX_RETRIES:
                    time.sleep(min(4.0, 0.75 * (2 ** (attempt - 1))))
                    continue
                raise NexusProviderError(f"Nexus STT transport failure: {exc}") from exc
        raise NexusProviderError(f"Nexus STT failed: {last_exc}")

    def synthesize_speech(self, text: str, *, voice: str = "Joanna") -> tuple[bytes, str, int]:
        """Generate spoken mentor feedback audio via Nexus TTS (polly-standard)."""
        if not self._should_use_live():
            raise NexusProviderError("Live Nexus AI required for speech synthesis.")

        t0 = time.perf_counter()
        url = self._url(self.settings.NEXUS_TTS_PATH)
        payload = {
            "model": self.settings.NEXUS_MODEL_TTS,
            "input": text[:2800],
            "voice": voice,
        }
        with httpx.Client(timeout=self.settings.NEXUS_TIMEOUT_SECONDS) as client:
            resp = client.post(url, headers=self._headers(), json=payload)
        if resp.status_code >= 400:
            raise NexusProviderError(
                f"Nexus TTS '{self.settings.NEXUS_MODEL_TTS}' error HTTP {resp.status_code}: {resp.text[:220]}"
            )
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return resp.content, self.settings.NEXUS_MODEL_TTS, elapsed_ms

    def probe_capabilities(self) -> dict[str, Any]:
        """Verify live Nexus capabilities across required modalities without assuming model names."""
        if not self._should_use_live():
            return {"ok": False, "error": "Nexus credentials not configured."}

        results: dict[str, Any] = {
            "base_url": self.settings.NEXUS_BASE_URL,
            "available_models_count": 0,
            "available_models": [],
            "modalities": {},
        }
        try:
            models = self.list_available_models()
            results["available_models"] = models
            results["available_models_count"] = len(models)
        except Exception as exc:
            results["list_models_error"] = str(exc)

        # 1. Text + JSON
        try:
            env = self.call_json(
                "Respond with JSON {\"status\": \"ok\"} only.",
                "Capability check.",
                max_tokens=80,
            )
            results["modalities"]["text_and_json"] = {
                "supported": True,
                "model": env.model,
                "latency_ms": env.latency_ms,
            }
        except Exception as exc:
            results["modalities"]["text_and_json"] = {"supported": False, "error": str(exc)}

        # 2. Vision (tiny 10x10 PNG)
        try:
            tiny_png = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAYAAACNMs+9AAAAFUlEQVR42mP8z8BQz0AEYBxVSF+FABJADveWkH6oAAAAAElFTkSuQmCC"
            )
            tmp = Path(self.settings.upload_path) / "_probe_tiny.png"
            tmp.write_bytes(tiny_png)
            try:
                env = self.analyze_image(tmp, "Return JSON identifying the dominant color.", max_tokens=100)
                results["modalities"]["image_understanding"] = {
                    "supported": True,
                    "model": env.model,
                    "latency_ms": env.latency_ms,
                }
            finally:
                tmp.unlink(missing_ok=True)
        except Exception as exc:
            results["modalities"]["image_understanding"] = {"supported": False, "error": str(exc)}

        # 3. Speech Transcription (whisper-1)
        results["modalities"]["audio_transcription"] = {
            "supported": self.settings.NEXUS_MODEL_TRANSCRIBE in results.get("available_models", []),
            "model": self.settings.NEXUS_MODEL_TRANSCRIBE,
            "endpoint": self.settings.NEXUS_TRANSCRIPTIONS_PATH,
        }

        # 4. Audio Generation / TTS (polly-standard)
        results["modalities"]["audio_generation_tts"] = {
            "supported": self.settings.NEXUS_MODEL_TTS in results.get("available_models", []),
            "model": self.settings.NEXUS_MODEL_TTS,
            "endpoint": self.settings.NEXUS_TTS_PATH,
        }

        results["ok"] = bool(results["modalities"].get("text_and_json", {}).get("supported"))
        return results
