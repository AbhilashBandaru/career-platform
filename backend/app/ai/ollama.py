"""The only place that talks to Ollama."""
import httpx


class OllamaError(Exception):
    pass


class OllamaClient:
    def __init__(self, base_url: str, transport: httpx.BaseTransport | None = None):
        self._base_url = base_url
        self._transport = transport

    def _request(self, method: str, path: str, timeout: float, **kwargs) -> dict:
        try:
            with httpx.Client(
                base_url=self._base_url, transport=self._transport,
                timeout=timeout, trust_env=False,
            ) as client:
                response = client.request(method, path, **kwargs)
                response.raise_for_status()
                return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc

    def installed_models(self) -> list[str]:
        data = self._request("GET", "/api/tags", timeout=3)
        return [model["name"] for model in data.get("models", [])]

    def running_models(self) -> list[dict]:
        return self._request("GET", "/api/ps", timeout=5).get("models", [])

    def chat(self, model: str, prompt: str, schema: dict | None = None,
             max_tokens: int = 800, timeout: float = 600) -> dict:
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "think": False,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": max_tokens},
            "keep_alive": "10m",
        }
        if schema:
            payload["format"] = schema
        return self._request("POST", "/api/chat", timeout=timeout, json=payload)
