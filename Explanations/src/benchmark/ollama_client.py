from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from benchmark.cohere_client import _try_load_dotenv, build_generation_messages


# The local daemon handles cloud authentication; direct requests use OLLAMA_HOST and OLLAMA_API_KEY.
DEFAULT_HOST = "http://localhost:11434"


class OllamaClientError(RuntimeError):
    pass


@dataclass(frozen=True)
class OllamaGenerationConfig:
    model: str = "gemma4:31b-cloud"
    temperature: float = 0.2
    max_output_tokens: int = 1200
    response_format: str = "json"
    timeout_s: float = 180.0


@dataclass(frozen=True)
class OllamaCallMetrics:
    provider: str
    model: str
    api_latency_s: float
    input_tokens: Optional[int]
    output_tokens: Optional[int]
    total_tokens: Optional[int]
    prompt_chars: int
    response_chars: int
    response_id: Optional[str] = None
    usage_snapshot: Optional[Dict[str, Any]] = None
    meta_snapshot: Optional[Dict[str, Any]] = None


class OllamaCandidateGenerator:
    def __init__(
        self,
        api_key: Optional[str] = None,
        host: Optional[str] = None,
        config: Optional[OllamaGenerationConfig] = None,
    ) -> None:
        _try_load_dotenv()
        self.host = (host or os.getenv("OLLAMA_HOST") or DEFAULT_HOST).rstrip("/")
        self.api_key = api_key or os.getenv("OLLAMA_API_KEY")
        self.config = config or OllamaGenerationConfig()
        self.last_metrics: Optional[OllamaCallMetrics] = None

        try:
            import requests  # type: ignore
        except ImportError as exc:
            raise OllamaClientError(
                "The 'requests' package is not installed. Install it before using "
                "the Ollama client."
            ) from exc
        self._requests = requests

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def generate_raw_json_text(self, prompt: str) -> str:
        messages: List[Dict[str, str]] = build_generation_messages(prompt)

        payload = {
            "model": self.config.model,
            "messages": messages,
            "stream": False,
            "format": self.config.response_format,
            "options": {
                "temperature": self.config.temperature,
                "num_predict": self.config.max_output_tokens,
            },
        }

        t0 = time.perf_counter()
        try:
            response = self._requests.post(
                f"{self.host}/api/chat",
                headers=self._headers(),
                data=json.dumps(payload),
                timeout=self.config.timeout_s,
            )
        except Exception as exc:  # noqa: BLE001
            raise OllamaClientError(
                f"Ollama chat request to {self.host} failed: {exc}. "
                "If you are using the local daemon, check that it is running "
                "(`ollama serve`) and that you are signed in (`ollama signin`)."
            ) from exc
        latency_s = time.perf_counter() - t0

        if response.status_code != 200:
            raise OllamaClientError(
                f"Ollama chat returned HTTP {response.status_code}: {response.text[:300]}"
            )

        try:
            body = response.json()
        except Exception as exc:  # noqa: BLE001
            raise OllamaClientError(
                f"Ollama response was not JSON: {response.text[:300]}"
            ) from exc

        raw_text = ((body.get("message") or {}).get("content") or "").strip()
        if not raw_text:
            raise OllamaClientError("Ollama returned an empty message content.")

        input_tokens = body.get("prompt_eval_count")
        output_tokens = body.get("eval_count")
        total_tokens = (
            input_tokens + output_tokens
            if isinstance(input_tokens, int) and isinstance(output_tokens, int)
            else None
        )

        self.last_metrics = OllamaCallMetrics(
            provider="ollama",
            model=self.config.model,
            api_latency_s=latency_s,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            prompt_chars=len(prompt),
            response_chars=len(raw_text),
            response_id=body.get("created_at"),
            usage_snapshot={
                "total_duration": body.get("total_duration"),
                "prompt_eval_count": input_tokens,
                "eval_count": output_tokens,
            },
            meta_snapshot={"done_reason": body.get("done_reason")},
        )

        return raw_text
