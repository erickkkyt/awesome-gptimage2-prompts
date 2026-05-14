#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from prompt_cleaning import (
    clean_social_prompt_shell,
    is_prompt_marker_without_body,
    is_unrecoverable_social_caption,
)


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSON_FILES = [
    ROOT / "data" / "gpt-image-2" / "x-discussions-verified.json",
    ROOT / "data" / "gpt-image-2" / "x-arena-likely.json",
    ROOT / "data" / "gpt-image-2" / "x-prompt-image-pairs.json",
    ROOT / "prompts" / "prompts.json",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Strip social-media wrapper text from stored prompt records."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report dirty prompt records without writing files.",
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="JSON files to clean. Defaults to the GPT-Image-2 source and export files.",
    )
    return parser.parse_args()


DROP = object()


def clean_prompt_fields(value: Any) -> tuple[Any, int, int]:
    if isinstance(value, list):
        changed = 0
        dropped = 0
        cleaned_items = []
        for item in value:
            cleaned_item, item_changed, item_dropped = clean_prompt_fields(item)
            if cleaned_item is DROP:
                dropped += item_dropped
                continue
            cleaned_items.append(cleaned_item)
            changed += item_changed
            dropped += item_dropped
        return cleaned_items, changed, dropped

    if isinstance(value, dict):
        changed = 0
        cleaned = dict(value)
        prompt = cleaned.get("prompt")
        if isinstance(prompt, str):
            next_prompt = clean_social_prompt_shell(prompt)
            if is_prompt_marker_without_body(next_prompt) or is_unrecoverable_social_caption(next_prompt):
                return DROP, changed, 1
            if next_prompt != prompt:
                cleaned["prompt"] = next_prompt
                changed += 1
        return cleaned, changed, 0

    return value, 0, 0


def main() -> int:
    args = parse_args()
    files = [Path(path) for path in args.files] if args.files else DEFAULT_JSON_FILES
    total_changed = 0
    total_dropped = 0

    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        cleaned, changed, dropped = clean_prompt_fields(data)
        total_changed += changed
        total_dropped += dropped
        print(f"{path.relative_to(ROOT)} changed_prompts={changed} dropped_records={dropped}")
        if (changed or dropped) and not args.check:
            path.write_text(
                json.dumps(cleaned, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

    return 1 if args.check and (total_changed or total_dropped) else 0


if __name__ == "__main__":
    raise SystemExit(main())
