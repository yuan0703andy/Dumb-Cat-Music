# Dumb-Cat-Music

Upload a dumb cat photo, let an LLM read it, pick one deliberately silly comedy
bit, and generate a short cat song with fal.ai music.

Current state: engine-first MVP scaffold. The UI is intentionally deferred until
the two engine functions are stable.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
```

Fill `.env` with:

- `FAL_KEY`
- `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`
- optional `DEEPSEEK_API_KEY` only if `CATMUSIC_ENABLE_DEEPSEEK_POLISH=1`

## Run Headless

```bash
python scripts/run_pipeline.py <photo> <male|female|none>
```

The script calls:

1. `engine.get_bits(photo, gender)` for photo reading, three bits, and story question.
2. `engine.make_song(bit, gender, reading, story)` for lyrics and fal.ai audio.

## Prompt Status

`engine/prompts.py` is deliberately left as P1 placeholder text. The engine will
raise a clear error until the hand-authored prompts are filled in.

Do not commit `.env` or `agent.md`.
