from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

VocalGender = Literal["male", "female", "none"]


@dataclass(frozen=True)
class Bit:
    title: str
    pov: str
    engine: str
    style_prompt: str
    load_bearing_detail: str
    angle_line: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Bit":
        return cls(
            title=str(data["title"]).strip(),
            pov=str(data["pov"]).strip(),
            engine=str(data["engine"]).strip(),
            style_prompt=str(data["style_prompt"]).strip(),
            load_bearing_detail=str(data["load_bearing_detail"]).strip(),
            angle_line=str(data["angle_line"]).strip(),
        )

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


BIT_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": [
        "title",
        "pov",
        "engine",
        "style_prompt",
        "load_bearing_detail",
        "angle_line",
    ],
    "properties": {
        "title": {"type": "string"},
        "pov": {"type": "string"},
        "engine": {"type": "string"},
        "style_prompt": {"type": "string"},
        "load_bearing_detail": {"type": "string"},
        "angle_line": {"type": "string"},
    },
    "additionalProperties": False,
}

BITS_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["bits", "story_question", "reading"],
    "properties": {
        "bits": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": BIT_JSON_SCHEMA,
        },
        "story_question": {"type": "string"},
        "reading": {
            "type": "object",
            "additionalProperties": True,
        },
    },
    "additionalProperties": False,
}

LYRICS_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["lyrics"],
    "properties": {
        "lyrics": {"type": "string"},
    },
    "additionalProperties": False,
}


def validate_vocal_gender(vocal_gender: str) -> VocalGender:
    if vocal_gender not in {"male", "female", "none"}:
        raise ValueError("vocal_gender must be one of: male, female, none")
    return vocal_gender  # type: ignore[return-value]


def validate_bits_payload(payload: dict[str, Any]) -> dict[str, Any]:
    bits = [Bit.from_dict(item) for item in payload["bits"]]
    if len(bits) != 3:
        raise ValueError("get_bits() must return exactly three bits")

    engines = [bit.engine for bit in bits]
    if len(set(engines)) != 3:
        raise ValueError("the three bits must use three distinct comedic engines")

    return {
        "bits": bits,
        "story_question": str(payload["story_question"]).strip(),
        "reading": dict(payload["reading"]),
    }
