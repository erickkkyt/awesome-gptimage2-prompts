#!/usr/bin/env python3

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SITE_REPO = Path("/Users/kkkk/Desktop/gptimg")
ENV_PATH = SITE_REPO / ".env.local"
SOURCE_EXPORT = ROOT / "prompts" / "prompts.json"
MAIN_GENERATED = SITE_REPO / "src/lib/generated/awesome-gptimage2-prompts.json"
SITE_ADDITIONS_GENERATED = SITE_REPO / "src/lib/generated/awesome-gptimage2-site-additions.json"
IMAGE_DIMENSIONS_GENERATED = (
    SITE_REPO / "src/lib/generated/gpt-image-2-prompt-image-dimensions.json"
)
LOCALE_FILES = [
    SITE_REPO / "src/lib/generated/awesome-gptimage2-prompts.i18n.zh.json",
    SITE_REPO / "src/lib/generated/awesome-gptimage2-prompts.i18n.fr.json",
    SITE_REPO / "src/lib/generated/awesome-gptimage2-prompts.i18n.ru.json",
    SITE_REPO / "src/lib/generated/awesome-gptimage2-prompts.i18n.pt.json",
    SITE_REPO / "src/lib/generated/awesome-gptimage2-prompts.i18n.ja.json",
    SITE_REPO / "src/lib/generated/awesome-gptimage2-prompts.i18n.ko.json",
]
REQUIRED_ENV_NAMES = [
    "R2_ENDPOINT",
    "R2_ACCESS_KEY_ID",
    "R2_SECRET_ACCESS_KEY",
    "R2_REGION",
    "R2_IMAGE_BUCKET_NAME",
    "R2_IMAGE_PUBLIC_URL",
]
ADDITIONS_IMPORTER = SITE_REPO / "scripts/import-awesome-gptimage2-site-additions.ts"


def load_env_names(path: Path) -> set[str]:
    names: set[str] = set()
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name = line.split("=", 1)[0].strip()
        if name:
            names.add(name)
    return names


def validate_generated_dataset(path: Path) -> tuple[int, list[str]]:
    data = json.loads(path.read_text())
    errors: list[str] = []
    if not isinstance(data, list) or not data:
        errors.append(f"generated dataset is empty or not a list: {path}")
        return 0, errors

    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            errors.append(f"entry {index} is not an object")
            continue
        if not item.get("id"):
            errors.append(f"entry {index} missing id")
        if not item.get("prompt"):
            errors.append(f"entry {index} missing prompt")
        images = item.get("images")
        if not isinstance(images, list) or not images or not all(
            isinstance(url, str) and url for url in images
        ):
            errors.append(f"entry {index} missing images")
    return len(data), errors


def validate_source_export_dimensions(path: Path) -> tuple[int, list[str]]:
    data = json.loads(path.read_text())
    errors: list[str] = []
    image_count = 0

    if not isinstance(data, list) or not data:
        return 0, [f"source export is empty or not a list: {path}"]

    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            errors.append(f"source entry {index} is not an object")
            continue

        images = item.get("images")
        if not isinstance(images, list) or not all(isinstance(image, str) for image in images):
            errors.append(f"source entry {index} missing images")
            continue

        dimensions = item.get("image_dimensions")
        if not isinstance(dimensions, list):
            errors.append(f"source entry {index} missing image_dimensions")
            continue

        by_image = {
            dimension.get("image"): dimension
            for dimension in dimensions
            if isinstance(dimension, dict)
        }

        for image in images:
            image_count += 1
            dimension = by_image.get(image)
            if not isinstance(dimension, dict):
                errors.append(f"source entry {index} missing dimensions for {image}")
                continue

            width = dimension.get("width")
            height = dimension.get("height")
            if not isinstance(width, int) or width <= 0:
                errors.append(f"source entry {index} invalid width for {image}")
            if not isinstance(height, int) or height <= 0:
                errors.append(f"source entry {index} invalid height for {image}")

            expected_aspect_ratio = f"{width} / {height}"
            if dimension.get("aspect_ratio") != expected_aspect_ratio:
                errors.append(f"source entry {index} invalid aspect_ratio for {image}")

    return image_count, errors


def load_generated_image_urls(*paths: Path) -> set[str]:
    urls: set[str] = set()
    for path in paths:
        if not path.exists():
            continue
        data = json.loads(path.read_text())
        if not isinstance(data, list):
            continue
        for item in data:
            if not isinstance(item, dict):
                continue
            images = item.get("images")
            if not isinstance(images, list):
                continue
            urls.update(image for image in images if isinstance(image, str) and image)
    return urls


def validate_generated_image_dimensions(path: Path, image_urls: set[str]) -> list[str]:
    if not path.exists():
        return [f"missing image dimensions dataset: {path}"]

    data = json.loads(path.read_text())
    errors: list[str] = []
    if not isinstance(data, dict) or not data:
        return [f"image dimensions dataset is empty or not an object: {path}"]

    missing_urls = sorted(url for url in image_urls if url not in data)
    if missing_urls:
        preview = ", ".join(missing_urls[:5])
        errors.append(
            f"missing image dimensions for {len(missing_urls)} generated urls: {preview}"
        )

    for url in sorted(image_urls):
        dimension = data.get(url)
        if not isinstance(dimension, dict):
            continue
        width = dimension.get("width")
        height = dimension.get("height")
        if not isinstance(width, int) or width <= 0:
            errors.append(f"invalid generated width for {url}")
        if not isinstance(height, int) or height <= 0:
            errors.append(f"invalid generated height for {url}")
        if dimension.get("aspectRatio") != f"{width} / {height}":
            errors.append(f"invalid generated aspectRatio for {url}")

    return errors


def detect_unstable_additions_key(path: Path) -> bool:
    text = path.read_text()
    return bool(re.search(r"site-additions/.+sourceOrder|padStart\(3,\s*['\"]0['\"]\)", text))


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if not SITE_REPO.exists():
        errors.append(f"site repo missing: {SITE_REPO}")
    if not ENV_PATH.exists():
        errors.append(f"env file missing: {ENV_PATH}")

    if errors:
        for item in errors:
            print(item, file=sys.stderr)
        return 1

    env_names = load_env_names(ENV_PATH)
    missing_env = [name for name in REQUIRED_ENV_NAMES if name not in env_names]
    if missing_env:
        errors.append(f"missing env names: {', '.join(missing_env)}")

    if not SOURCE_EXPORT.exists():
        errors.append(f"missing source export: {SOURCE_EXPORT}")
        source_image_count = 0
    else:
        source_image_count, source_dimension_errors = validate_source_export_dimensions(
            SOURCE_EXPORT
        )
        errors.extend(source_dimension_errors)

    if not MAIN_GENERATED.exists():
        errors.append(f"missing generated dataset: {MAIN_GENERATED}")
        entry_count = 0
    else:
        entry_count, dataset_errors = validate_generated_dataset(MAIN_GENERATED)
        errors.extend(dataset_errors)

    generated_image_urls = load_generated_image_urls(
        MAIN_GENERATED, SITE_ADDITIONS_GENERATED
    )
    errors.extend(
        validate_generated_image_dimensions(
            IMAGE_DIMENSIONS_GENERATED, generated_image_urls
        )
    )

    missing_locale_files = [str(path) for path in LOCALE_FILES if not path.exists()]
    if missing_locale_files:
        errors.append(f"missing locale files: {', '.join(missing_locale_files)}")

    if ADDITIONS_IMPORTER.exists() and detect_unstable_additions_key(ADDITIONS_IMPORTER):
        warnings.append(
            "site additions importer still uses a sourceOrder-based object path; main pipeline is stable-key based."
        )

    if warnings:
        for item in warnings:
            print(f"warning: {item}", file=sys.stderr)

    if errors:
        for item in errors:
            print(item, file=sys.stderr)
        return 1

    print(
        f"ok generated_entries={entry_count} source_images={source_image_count} generated_image_dimensions={len(generated_image_urls)} locales={len(LOCALE_FILES)} env_names={len(REQUIRED_ENV_NAMES)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
