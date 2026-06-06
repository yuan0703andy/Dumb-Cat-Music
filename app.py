from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import gradio as gr

from engine import get_bits, make_song


def generate_bits(
    photo: str | None,
    vocal_gender: str,
    progress: gr.Progress = gr.Progress(track_tqdm=True),
) -> tuple[str, str, str, str, dict[str, Any], str]:
    if not photo:
        raise gr.Error("請先上傳一張貓照片")

    progress(0.1, desc="Reading photo and generating 3 bits")
    payload = get_bits(photo, vocal_gender)  # type: ignore[arg-type]
    bits = payload["bits"]
    state = {
        "photo": photo,
        "vocal_gender": vocal_gender,
        "bits": [bit.to_dict() for bit in bits],
        "story_question": payload["story_question"],
        "reading": payload["reading"],
    }
    progress(1.0, desc="Bits ready")
    return (
        _bit_markdown(0, bits[0]),
        _bit_markdown(1, bits[1]),
        _bit_markdown(2, bits[2]),
        payload["story_question"],
        state,
        "3 bits generated. Choose one, then click Make song.",
    )


def generate_song(
    bit_index: int,
    story: str,
    state: dict[str, Any] | None,
    progress: gr.Progress = gr.Progress(track_tqdm=True),
) -> tuple[str | None, str | None, str, str, str, str]:
    if not state:
        raise gr.Error("請先產生 3 個梗")

    progress(0.1, desc="Writing lyrics and generating music")
    bits = state["bits"]
    bit = _bit_from_state(bits[int(bit_index)])
    result = make_song(
        bit=bit,
        vocal_gender=state["vocal_gender"],
        reading=state["reading"],
        story=story.strip() or None,
    )
    progress(0.85, desc="Downloading mp3 preview")
    audio_path = _download_audio(result["audio_url"])
    progress(1.0, desc="Song ready")
    return (
        audio_path,
        audio_path,
        result["lyrics"],
        result["style_prompt"],
        result["audio_url"],
        "Song ready. Use the download file block if the audio player's download button is flaky.",
    )


def _bit_from_state(data: dict[str, Any]):
    from engine.schema import Bit

    return Bit.from_dict(data)


def _bit_markdown(index: int, bit) -> str:
    return "\n".join(
        [
            f"### {index}. {bit.title}",
            "",
            f"**engine:** `{bit.engine}`",
            "",
            bit.angle_line,
            "",
            f"**detail:** {bit.load_bearing_detail}",
            "",
            f"**style:** {bit.style_prompt}",
        ]
    )


def _download_audio(audio_url: str) -> str:
    import httpx

    output_dir = Path(tempfile.gettempdir()) / "dumb-cat-music"
    output_dir.mkdir(exist_ok=True)
    output_path = output_dir / f"cat-song-{abs(hash(audio_url))}.mp3"
    if not output_path.exists():
        response = httpx.get(audio_url, follow_redirects=True, timeout=60)
        response.raise_for_status()
        output_path.write_bytes(response.content)
    return str(output_path)


def build_app() -> gr.Blocks:
    with gr.Blocks(title="Dumb Cat Music") as demo:
        gr.Markdown("# Dumb Cat Music Debug UI")
        gr.Markdown("上傳貓照 → 產 3 個梗 → 選一個產歌。")

        state = gr.State(value=None)
        status = gr.Textbox(label="Status", value="Idle", interactive=False)

        with gr.Row():
            photo = gr.Image(label="Cat photo", type="filepath")
            with gr.Column():
                vocal_gender = gr.Radio(
                    choices=["female", "male", "none"],
                    value="female",
                    label="Vocal gender",
                )
                gen_bits_btn = gr.Button("Generate 3 bits", variant="primary")

        with gr.Row():
            bit0 = gr.Markdown(label="Bit 0")
            bit1 = gr.Markdown(label="Bit 1")
            bit2 = gr.Markdown(label="Bit 2")

        with gr.Row():
            bit_index = gr.Radio(
                choices=[0, 1, 2],
                value=0,
                label="Choose bit",
                type="value",
            )
            with gr.Column():
                question = gr.Textbox(label="Story question", interactive=False)
                story = gr.Textbox(label="Optional story", placeholder="可留空")
                gen_song_btn = gr.Button("Make song", variant="primary")

        audio = gr.Audio(label="Generated audio", type="filepath")
        audio_file = gr.File(label="Download mp3")
        lyrics = gr.Textbox(label="Lyrics", lines=12)
        style_prompt = gr.Textbox(label="Style prompt", lines=3)
        audio_url = gr.Textbox(label="fal.ai audio URL", lines=1)

        gen_bits_btn.click(
            fn=generate_bits,
            inputs=[photo, vocal_gender],
            outputs=[bit0, bit1, bit2, question, state, status],
        )

        gen_song_btn.click(
            fn=generate_song,
            inputs=[bit_index, story, state],
            outputs=[audio, audio_file, lyrics, style_prompt, audio_url, status],
        )

    return demo


def main() -> None:
    demo = build_app()
    demo.launch(share=True)


if __name__ == "__main__":
    main()
