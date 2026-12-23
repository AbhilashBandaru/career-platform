"""Ask the model for JSON of a fixed shape, check it, and retry once."""
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.ai.ollama import OllamaClient, OllamaError
from app.core.config import get_settings

Shape = TypeVar("Shape", bound=BaseModel)


class AIError(Exception):
    """The message is shown to the user."""


def inline_schema(model: type[BaseModel]) -> dict:
    """JSON schema with nested definitions written in place."""
    schema = model.model_json_schema()
    definitions = schema.pop("$defs", {})

    def expand(node):
        if isinstance(node, list):
            return [expand(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return expand(definitions[node["$ref"].rsplit("/", 1)[-1]])
        return {key: expand(value) for key, value in node.items()}

    return expand(schema)


def generate(prompt: str, shape: type[Shape], client: OllamaClient | None = None,
             model: str | None = None) -> Shape:
    settings = get_settings()
    client = client or OllamaClient(settings.ollama_url)
    for _ in range(2):
        try:
            reply = client.chat(model or settings.ollama_model, prompt, inline_schema(shape),
                                max_tokens=3000, timeout=180)
        except OllamaError:
            raise AIError("The AI model did not answer. Check that Ollama is running.") from None
        if reply.get("done_reason") == "length":
            raise AIError("The AI answer was too long and got cut off.")
        try:
            return shape.model_validate_json(reply.get("message", {}).get("content", ""))
        except ValidationError:
            prompt += "\n\nYour last answer did not match the required JSON format. Try again."
    raise AIError("The AI model returned an unusable answer. Try again.")
