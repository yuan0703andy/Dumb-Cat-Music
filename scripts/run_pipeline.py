from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import get_bits, make_song  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Cat Music engine without the UI.")
    parser.add_argument("photo", help="Path to a cat photo")
    parser.add_argument("gender", choices=["male", "female", "none"], help="Vocal gender")
    parser.add_argument("--story", default=None, help="Optional story hook answer")
    parser.add_argument("--bit-index", type=int, default=0, choices=[0, 1, 2], help="Bit to use")
    args = parser.parse_args()

    try:
        bits_payload = get_bits(args.photo, args.gender)
        print("Generated bits:")
        for idx, bit in enumerate(bits_payload["bits"]):
            print(f"{idx}. {bit.title} — {bit.angle_line} [{bit.engine}]")

        bit = bits_payload["bits"][args.bit_index]
        result = make_song(
            bit=bit,
            vocal_gender=args.gender,
            reading=bits_payload["reading"],
            story=args.story,
        )
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
