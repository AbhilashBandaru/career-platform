import json

import httpx
import pytest

from app import health
from app.ai.ollama import OllamaClient, OllamaError
from evals.benchmark import benchmark, score_extraction, tokens_per_second

GOOD = json.dumps({"name": "Asha Verma", "email": "asha.verma@example.com",
                   "skills": ["Python", "SQL", "Git", "FastAPI"]})


def test_double(handler):
    """A test-only stand-in for the Ollama server."""
    return OllamaClient("http://ollama.test", transport=httpx.MockTransport(handler))


test_double.__test__ = False


def test_lists_installed_models():
    client = test_double(lambda r: httpx.Response(200, json={"models": [{"name": "m:1"}]}))
    assert client.installed_models() == ["m:1"]


@pytest.mark.parametrize("response", [httpx.Response(500), httpx.Response(200, text="not json")])
def test_bad_reply_raises(response):
    with pytest.raises(OllamaError):
        test_double(lambda r: response).installed_models()


@pytest.mark.parametrize("content,expected", [
    (GOOD, 1.0), ("not json", 0.0), ("{}", 0.0), ("[1]", 0.0),
])
def test_extraction_score(content, expected):
    assert score_extraction(content) == expected


def test_invented_skill_lowers_score():
    data = json.loads(GOOD)
    data["skills"].append("Kubernetes")
    assert score_extraction(json.dumps(data)) < 1.0


def test_tokens_per_second():
    assert tokens_per_second({"eval_count": 50, "eval_duration": 2_000_000_000}) == 25.0
    assert tokens_per_second({}) == 0.0


def test_benchmark_collects_measurements():
    def handler(request):
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": "m:1", "size": 100, "size_vram": 80}]})
        return httpx.Response(200, json={"message": {"content": GOOD},
                                         "eval_count": 10, "eval_duration": 1_000_000_000})

    result = benchmark(test_double(handler), "m:1")
    assert result["gpu_percent"] == 80
    assert [t["task"] for t in result["tasks"]] == ["extraction", "rewrite", "interview"]
    assert result["tasks"][0]["score"] == 1.0


@pytest.mark.parametrize("models,ok", [(["qwen3.5:4b"], True), ([], False)])
def test_model_check(monkeypatch, models, ok):
    monkeypatch.setattr(health.get_settings(), "ollama_model", "qwen3.5:4b")
    monkeypatch.setattr(OllamaClient, "installed_models", lambda self: models)
    assert health.check_ai_model()[0] is ok


def test_model_check_when_ollama_is_off(monkeypatch):
    def fail(self):
        raise OllamaError("off")

    monkeypatch.setattr(OllamaClient, "installed_models", fail)
    assert health.check_ai_model() == (False, "Ollama is not running.")
