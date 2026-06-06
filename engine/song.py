from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from .prompts import CHINESE_POLISH_PROMPT, LYRIC_PROMPT
from .schema import LYRICS_RESPONSE_SCHEMA, Bit, VocalGender, validate_vocal_gender

load_dotenv()

FAL_MODEL = "fal-ai/minimax-music/v2.6"


def make_song(
    bit: Bit,
    vocal_gender: VocalGender,
    reading: dict[str, Any],
    story: str | None = None,
) -> dict[str, str]:
    """Generate lyrics for one selected bit, then generate music with fal.ai."""
    validate_vocal_gender(vocal_gender)
    _ensure_prompt_ready("LYRIC_PROMPT", LYRIC_PROMPT)

    lyrics = _make_lyrics(bit=bit, vocal_gender=vocal_gender, reading=reading, story=story)
    if _deepseek_polish_enabled():
        lyrics = _polish_lyrics(lyrics=lyrics, bit=bit, reading=reading, story=story)

    _log_bit_selection(bit=bit, vocal_gender=vocal_gender, story=story)
    style_prompt = _music_style_prompt(bit.style_prompt)
    audio_url = _generate_music(style_prompt=style_prompt, lyrics=lyrics)
    return {"audio_url": audio_url, "lyrics": lyrics, "style_prompt": style_prompt}


def _make_lyrics(
    bit: Bit,
    vocal_gender: VocalGender,
    reading: dict[str, Any],
    story: str | None,
) -> str:
    fusion_relation = "contrast" if story else "invent_plausible_funny_detail"
    prompt = _fill_prompt(
        LYRIC_PROMPT,
        {
            "[[BIT]]": json.dumps(bit.to_dict(), ensure_ascii=False),
            "[[READING]]": json.dumps(reading, ensure_ascii=False),
            "[[STORY]]": story or "",
            "[[FUSION_RELATION]]": fusion_relation,
            "[[VOCAL_GENDER]]": vocal_gender,
        },
    )
    response = _text_json(prompt=prompt, schema=LYRICS_RESPONSE_SCHEMA, schema_name="cat_lyrics")
    return str(response["lyrics"]).strip()


def _text_json(prompt: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]:
    if os.getenv("ANTHROPIC_API_KEY"):
        return _anthropic_text_json(prompt, schema, schema_name)
    if os.getenv("OPENAI_API_KEY"):
        return _openai_text_json(prompt, schema, schema_name)
    raise RuntimeError("Set ANTHROPIC_API_KEY or OPENAI_API_KEY in the environment")


def _anthropic_text_json(prompt: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]:
    from anthropic import Anthropic

    client = Anthropic()
    response = client.messages.create(
        model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
        max_tokens=1800,
        messages=[{"role": "user", "content": prompt}],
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


def _openai_text_json(prompt: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]:
    from openai import OpenAI

    client = OpenAI()
    response = client.responses.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        input=prompt,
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


def _deepseek_polish_enabled() -> bool:
    return os.getenv("CATMUSIC_ENABLE_DEEPSEEK_POLISH") == "1" and bool(os.getenv("DEEPSEEK_API_KEY"))


def _polish_lyrics(lyrics: str, bit: Bit, reading: dict[str, Any], story: str | None) -> str:
    _ensure_prompt_ready("CHINESE_POLISH_PROMPT", CHINESE_POLISH_PROMPT)
    from openai import OpenAI

    client = OpenAI(
        api_key=os.environ["DEEPSEEK_API_KEY"],
        base_url="https://api.deepseek.com",
        timeout=45,
    )
    prompt = _fill_prompt(CHINESE_POLISH_PROMPT, {"[[ROUGH_LYRICS]]": lyrics})
    response = client.chat.completions.create(
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        messages=[
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "bit": bit.to_dict(),
                        "reading": reading,
                        "story": story,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        temperature=0.7,
        max_tokens=600,
        extra_body={"thinking": {"type": "disabled"}},
    )
    return response.choices[0].message.content.strip()


def _generate_music(style_prompt: str, lyrics: str) -> str:
    if not os.getenv("FAL_KEY"):
        raise RuntimeError("Set FAL_KEY in the environment")

    import fal_client

    result = fal_client.subscribe(
        FAL_MODEL,
        arguments={
            "prompt": style_prompt,
            "lyrics": lyrics,
            "audio_setting": {
                "sample_rate": 44100,
                "bitrate": 256000,
                "format": "mp3",
            },
        },
        with_logs=True,
    )
    try:
        return str(result["audio"]["url"])
    except KeyError as exc:
        raise RuntimeError(f"fal response did not contain audio.url: {result}") from exc


def _music_style_prompt(style_prompt: str) -> str:
    controls = [
        "vocals start immediately",
        "no long intro",
        "short intro under 1 second",
        "clear Mandarin diction",
        "dry lead vocal upfront",
        "no filler syllables",
    ]
    missing = [control for control in controls if control.lower() not in style_prompt.lower()]
    if not missing:
        return style_prompt
    return style_prompt.rstrip(" .") + ", " + ", ".join(missing)


def _log_bit_selection(bit: Bit, vocal_gender: VocalGender, story: str | None) -> None:
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    event = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": "bit_selected",
        "vocal_gender": vocal_gender,
        "story_present": bool(story),
        "bit": bit.to_dict(),
    }
    with (log_dir / "bit_selections.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")


def _ensure_prompt_ready(name: str, prompt: str) -> None:
    if "FILL AFTER P1" in prompt:
        raise RuntimeError(f"{name} is still a placeholder in engine/prompts.py")


def _fill_prompt(template: str, replacements: dict[str, str]) -> str:
    prompt = template
    for name, value in replacements.items():
        prompt = prompt.replace(name, value)
    return prompt
