from __future__ import annotations

import base64
import json
import mimetypes
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from .prompts import PREMISE_PROMPT
from .schema import BITS_RESPONSE_SCHEMA, VocalGender, validate_bits_payload, validate_vocal_gender

load_dotenv()


def get_bits(photo_path: str, vocal_gender: VocalGender) -> dict[str, Any]:
    """Return three distinct Bit objects, a photo-aware story question, and reading data."""
    validate_vocal_gender(vocal_gender)
    _ensure_prompt_ready("PREMISE_PROMPT", PREMISE_PROMPT)
    photo = Path(photo_path).expanduser().resolve()
    if not photo.exists():
        raise FileNotFoundError(photo)

    prompt = _fill_prompt(PREMISE_PROMPT, {"[[VOCAL_GENDER]]": vocal_gender})
    payload = _vision_json(prompt=prompt, photo_path=photo, schema=BITS_RESPONSE_SCHEMA, schema_name="cat_bits")
    return validate_bits_payload(payload)


def _ensure_prompt_ready(name: str, prompt: str) -> None:
    if "FILL AFTER P1" in prompt:
        raise RuntimeError(f"{name} is still a placeholder in engine/prompts.py")


def _fill_prompt(template: str, replacements: dict[str, str]) -> str:
    prompt = template
    for name, value in replacements.items():
        prompt = prompt.replace(name, value)
    return prompt


def _vision_json(prompt: str, photo_path: Path, schema: dict[str, Any], schema_name: str) -> dict[str, Any]:
    if os.getenv("ANTHROPIC_API_KEY"):
        return _anthropic_vision_json(prompt, photo_path, schema, schema_name)
    if os.getenv("OPENAI_API_KEY"):
        return _openai_vision_json(prompt, photo_path, schema, schema_name)
    raise RuntimeError("Set ANTHROPIC_API_KEY or OPENAI_API_KEY in the environment")


def _anthropic_vision_json(
    prompt: str,
    photo_path: Path,
    schema: dict[str, Any],
    schema_name: str,
) -> dict[str, Any]:
    from anthropic import Anthropic

    media_type = _media_type(photo_path)
    image_b64 = base64.b64encode(photo_path.read_bytes()).decode("utf-8")
    client = Anthropic()
    response = client.messages.create(
        model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
        max_tokens=1800,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_b64,
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            }
        ],
        tools=[
            {
                "name": schema_name,
                "description": "Emit the requested structured JSON.",
                "input_schema": schema,
            }
        ],
        tool_choice={"type": "tool", "name": schema_name},
    )
    for block in response.content:
        if block.type == "tool_use":
            return dict(block.input)
    raise RuntimeError("Anthropic response did not contain the expected tool output")


def _openai_vision_json(
    prompt: str,
    photo_path: Path,
    schema: dict[str, Any],
    schema_name: str,
) -> dict[str, Any]:
    from openai import OpenAI

    data_url = _data_url(photo_path)
    client = OpenAI()
    response = client.responses.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": prompt},
                    {"type": "input_image", "image_url": data_url, "detail": "low"},
                ],
            }
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": schema_name,
                "schema": schema,
                "strict": False,
            }
        },
    )
    return json.loads(response.output_text)


def _data_url(path: Path) -> str:
    media_type = _media_type(path)
    image_b64 = base64.b64encode(path.read_bytes()).decode("utf-8")
    return f"data:{media_type};base64,{image_b64}"


def _media_type(path: Path) -> str:
    media_type, _ = mimetypes.guess_type(path)
    if media_type not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
        raise ValueError("photo must be a JPEG, PNG, WEBP, or non-animated GIF")
    return media_type
