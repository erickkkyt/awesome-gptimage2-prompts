#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

from PIL import Image

from prompt_cleaning import (
    clean_social_prompt_shell,
    is_prompt_marker_without_body,
    is_unrecoverable_social_caption,
    normalize_text,
)


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "gpt-image-2"
VERIFIED_PATH = DATA_DIR / "x-discussions-verified.json"
LIKELY_PATH = DATA_DIR / "x-arena-likely.json"
PAIRS_PATH = DATA_DIR / "x-prompt-image-pairs.json"
ASSET_DIR = ROOT / "assets" / "gpt-image-2-x-discussions"
SUMMARY_PATH = ROOT / "tmp" / "gptimage2-latest-ingest-summary.json"
LEGACY_HOST = "https://api.twitterapi.io"
BLIPBIRD_HOST = "https://api.blipbird.com"
DEFAULT_QUERIES = [
    '"GPT Image 2" "Prompt:" filter:images -filter:retweets',
    '"GPT-Image-2" prompt filter:images -filter:retweets',
    '"GPT image 2 on ChatGPT" prompt filter:images -filter:retweets',
    '"GPT Image 2" result prompt filter:images -filter:retweets',
    '#GPTImage2 prompt filter:images -filter:retweets',
    '"GPT_Image2" prompt filter:images -filter:retweets',
    '"gpt image 2" "create" filter:images -filter:retweets',
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest new GPT-Image-2 prompt-image pairs from X."
    )
    parser.add_argument("--target", type=int, default=100)
    parser.add_argument("--max-pages-per-query", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--since-days",
        type=int,
        help="Only accept tweets from the last N days. Also adds a since:YYYY-MM-DD search operator.",
    )
    parser.add_argument(
        "--since-date",
        help="Only accept tweets on or after this YYYY-MM-DD date. Overrides --since-days.",
    )
    parser.add_argument(
        "--min-prompt-chars",
        type=int,
        default=60,
        help="Reject extracted prompts shorter than this value.",
    )
    parser.add_argument(
        "--tweet-ids",
        help="Comma- or space-separated tweet IDs to ingest before search queries.",
    )
    return parser.parse_args()


def load_json(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: list[dict[str, Any]]) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def load_seen_post_urls(*groups: list[dict[str, Any]]) -> set[str]:
    urls: set[str] = set()
    for group in groups:
        for item in group:
            post_url = item.get("post_url")
            if isinstance(post_url, str) and post_url:
                urls.add(post_url)
    return urls


def prompt_dedupe_key(value: str) -> str:
    value = normalize_text(value).lower()
    value = re.sub(r"https?://\S+", "", value)
    value = re.sub(r"[^\w\u3400-\u9fff]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def load_seen_prompt_keys(*groups: list[dict[str, Any]]) -> set[str]:
    keys: set[str] = set()
    for group in groups:
        for item in group:
            prompt = item.get("prompt")
            if isinstance(prompt, str) and prompt:
                key = prompt_dedupe_key(prompt)
                if key:
                    keys.add(key)
    return keys


def normalize_post_url(value: str) -> str:
    match = re.search(r"/status/(\d+)", value)
    if not match:
        return value
    handle_match = re.search(r"x\.com/([^/]+)/status/", value)
    handle = handle_match.group(1) if handle_match else "i"
    return f"https://x.com/{handle}/status/{match.group(1)}"


def tweet_to_post_url(tweet: dict[str, Any]) -> str:
    return normalize_post_url(
        tweet.get("url") or tweet.get("twitterUrl") or f"https://x.com/i/status/{tweet['id']}"
    )


PROMPT_MARKERS = [
    r"gpt[-_ ]?image[-_ ]?2(?:\.\d+)?\s+(?:storyboard\s+)?prompt\s*(?:[:\uFF1A;\uFF1B]|[\U0001F447\u2B07\u2935][\uFE0E\uFE0F\U0001F3FB-\U0001F3FF]*)",
    r"(?<![\"'])\bprompt\s*(?:[:\uFF1A;\uFF1B]|[\U0001F447\u2B07\u2935][\uFE0E\uFE0F\U0001F3FB-\U0001F3FF]*)",
    r"(?:提示词(?:如下)?|プロンプト|프롬프트)\s*(?:[:\uFF1A;\uFF1B]|[\U0001F447\u2B07\u2935][\uFE0E\uFE0F\U0001F3FB-\U0001F3FF]*)",
    r"here'?s the exact prompt\s*(?:[:\uFF1A;\uFF1B]|[\U0001F447\u2B07\u2935][\uFE0E\uFE0F\U0001F3FB-\U0001F3FF]*)",
    r"exact prompt\s*(?:[:\uFF1A;\uFF1B]|[\U0001F447\u2B07\u2935][\uFE0E\uFE0F\U0001F3FB-\U0001F3FF]*)",
]
PROMPT_END_MARKERS = [
    r"\n\s*(?:result|results|output|outputs|generated|image|images)\s*[:：]\s*$",
    r"\n\s*(?:result|results|output|outputs|generated|image|images)\s*[:：]\s*\n",
    r"\n\s*(?:try it yourself|repost|which one wins|gpt image 2 is on|nano banana)",
]


def extract_prompt(text: str) -> tuple[str | None, str]:
    clean_text = normalize_text(text)
    lower_text = clean_text.lower()
    if "gpt image 2" not in lower_text and "gpt-image-2" not in lower_text and "gpt_image2" not in lower_text:
        return None, "not_gpt_image_2_related"

    for marker in PROMPT_MARKERS:
        match = re.search(marker, clean_text, flags=re.IGNORECASE)
        if not match:
            continue
        prompt = clean_text[match.end() :].strip(" \n:-")
        for end_marker in PROMPT_END_MARKERS:
            end_match = re.search(end_marker, prompt, flags=re.IGNORECASE)
            if end_match:
                prompt = prompt[: end_match.start()]
                break
        prompt = clean_social_prompt_shell(prompt)
        if prompt:
            return prompt, "marker"

    do_this_match = re.search(
        r"\bdo this for [^:\n]{1,120}:\s*",
        clean_text,
        flags=re.IGNORECASE,
    )
    if do_this_match:
        prompt = clean_social_prompt_shell(clean_text[do_this_match.start() :])
        if prompt:
            return prompt, "do_this_prompt"

    if re.search(r"\b(create|generate|make|design|draw|render)\b", clean_text, re.I):
        prompt = re.sub(
            r"^.*?gpt[-_ ]?image[-_ ]?2(?:\.\d+)?[^A-Za-z\u3400-\u9fff]*",
            "",
            clean_text,
            flags=re.I | re.S,
        ).strip(" \n:-")
        prompt = clean_social_prompt_shell(prompt)
        if prompt:
            return prompt, "whole_text_after_model_marker"

    return None, "prompt_not_recoverable"


def reject_low_value_prompt(prompt: str) -> str | None:
    compact = " ".join(prompt.lower().split())

    if re.search(r"\b(driving license|driver'?s license|passport|id card)\b", compact):
        return "sensitive_identity_document_prompt"

    if "comment" in compact and "full prompt" in compact:
        return "full_prompt_not_present"

    if "link in the comments below" in compact or "link in comments below" in compact:
        return "full_prompt_not_present"

    if re.fullmatch(r"(?:in\s+)?comments?\.?", compact):
        return "full_prompt_not_present"

    if "prompts are already divided into many groups" in compact:
        return "discussion_not_prompt"

    if re.search(r"\bchatgpt\s+prompts?\b", compact) and re.search(
        r"\b(?:free|guide|links?|comments?)\b", compact
    ):
        return "prompt_collection_promo_not_reusable"

    if re.search(r"\bfull\s+(?:original\s+)?prompt\s+below\s*$", compact):
        return "full_prompt_not_present"

    if re.search(r"paste your prom[p]?t.*storyboard", compact):
        return "storyboard_placeholder_not_reusable"

    if re.fullmatch(
        r"(?:and )?result\.?\s*generate a storyboard using this character and aesthetic for a lifestyle product ad\.?",
        compact,
    ):
        return "too_vague_to_reuse"

    if is_prompt_marker_without_body(prompt):
        return "prompt_marker_without_body"

    if is_unrecoverable_social_caption(prompt):
        return "prompt_not_recoverable_from_caption"

    if compact.startswith("works great for ") and "see what it will create" in compact:
        return "discussion_not_prompt"

    return None


def media_items(tweet: dict[str, Any]) -> list[dict[str, Any]]:
    media = tweet.get("extendedEntities", {}).get("media")
    if not isinstance(media, list):
        media = tweet.get("entities", {}).get("media")
    if not isinstance(media, list):
        return []
    return [
        item
        for item in media
        if isinstance(item, dict)
        and item.get("type") == "photo"
        and isinstance(item.get("media_url_https"), str)
    ]


def best_media_url(item: dict[str, Any]) -> str:
    base = item["media_url_https"]
    parsed = urllib.parse.urlparse(base)
    extension = Path(parsed.path).suffix.lstrip(".") or "jpg"
    return f"{base}?format={extension}&name=orig"


def slugify(value: str, fallback: str) -> str:
    ascii_value = value.encode("ascii", "ignore").decode("ascii").lower()
    tokens = re.findall(r"[a-z0-9]+", ascii_value)
    if not tokens:
        return fallback
    stopwords = {
        "a",
        "an",
        "and",
        "for",
        "from",
        "in",
        "of",
        "on",
        "the",
        "to",
        "with",
    }
    cleaned = [token for token in tokens if token not in stopwords]
    return "-".join((cleaned or tokens)[:7])[:80].strip("-") or fallback


def published_date(value: str) -> str:
    try:
        return parsedate_to_datetime(value).date().isoformat()
    except Exception:
        return datetime.utcnow().date().isoformat()


def parse_since_date(args: argparse.Namespace) -> datetime | None:
    if args.since_date:
        return datetime.fromisoformat(args.since_date).replace(tzinfo=timezone.utc)

    if args.since_days is None:
        return None

    if args.since_days <= 0:
        raise SystemExit("--since-days must be greater than 0")

    return datetime.now(timezone.utc) - timedelta(days=args.since_days)


def tweet_created_at(value: str) -> datetime | None:
    try:
        parsed = parsedate_to_datetime(value)
    except Exception:
        return None

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def x_reader() -> tuple[str, str]:
    key = os.getenv("BLIPBIRD_API_KEY", "").strip()
    if key:
        return BLIPBIRD_HOST, key
    old = os.getenv("TWITTERAPI_IO_API_KEY", "").strip()
    if not old:
        raise SystemExit("Set BLIPBIRD_API_KEY to read X posts")
    return LEGACY_HOST, old


def read_x(reader: tuple[str, str], path: str, params: dict[str, str]) -> dict[str, Any]:
    host, key = reader
    req = urllib.request.Request(f"{host}/twitter/{path}?{urllib.parse.urlencode(params)}")
    req.add_unredirected_header("X-API-Key", key)
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 410 and host == LEGACY_HOST:
            raise SystemExit("TwitterAPI.io discontinued service (410). Set BLIPBIRD_API_KEY.") from exc
        raise
    if data.get("error") or data.get("status") in ("error", "failed"):
        raise ValueError("X provider rejected the request")
    if not isinstance(data.get("tweets"), list):
        raise ValueError("Missing tweets in X response")
    return data


def request_json(query: str, cursor: str | None, reader: tuple[str, str]) -> dict[str, Any]:
    params = {"query": query, "queryType": "Latest"}
    if cursor:
        params["cursor"] = cursor
    return read_x(reader, "tweet/advanced_search", params)


def parse_tweet_ids(value: str | None) -> list[str]:
    if not value:
        return []
    return [item for item in re.split(r"[\s,]+", value.strip()) if item]


def request_tweets_by_ids(tweet_ids: list[str], reader: tuple[str, str]) -> list[dict[str, Any]]:
    if not tweet_ids:
        return []
    params = {"tweet_ids": ",".join(tweet_ids)}
    return read_x(reader, "tweets", params)["tweets"]


def download(url: str, path: Path) -> None:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        path.write_bytes(response.read())


def local_image_dimensions(local_image: str) -> dict[str, str | int]:
    path = ROOT / local_image
    with Image.open(path) as image:
        width, height = image.size
    return {
        "image": local_image,
        "width": width,
        "height": height,
        "aspect_ratio": f"{width} / {height}",
    }


def sort_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        records,
        key=lambda item: (item.get("published_at", ""), item.get("id", "")),
        reverse=True,
    )


def main() -> int:
    args = parse_args()
    reader = x_reader()
    source = "Blipbird" if reader[0] == BLIPBIRD_HOST else "twitterapi.io"

    verified = load_json(VERIFIED_PATH)
    likely = load_json(LIKELY_PATH)
    pairs = load_json(PAIRS_PATH)
    seen_urls = load_seen_post_urls(verified, likely, pairs)
    seen_prompt_keys = load_seen_prompt_keys(verified, likely, pairs)
    seen_pair_ids = {item["id"] for item in pairs}
    seen_local_images = {item["local_image"] for item in pairs}
    since_date = parse_since_date(args)
    since_search_operator = since_date.date().isoformat() if since_date else None
    accepted_groups: list[dict[str, Any]] = []
    accepted_pairs: list[dict[str, Any]] = []
    accepted_urls: set[str] = set()
    rejected: list[dict[str, Any]] = []
    inspected = 0

    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    def process_tweet(tweet: dict[str, Any]) -> None:
        nonlocal inspected
        inspected += 1
        post_url = tweet_to_post_url(tweet)
        created_at = tweet_created_at(tweet.get("createdAt") or "")
        if since_date:
            if not created_at:
                rejected.append({"url": post_url, "reason": "missing_created_at_for_since_filter"})
                return
            if created_at < since_date:
                rejected.append({"url": post_url, "reason": "older_than_since_date"})
                return
        if post_url in seen_urls or post_url in accepted_urls:
            rejected.append({"url": post_url, "reason": "duplicate_post_url"})
            return

        prompt, prompt_reason = extract_prompt(tweet.get("text") or "")
        if not prompt or len(prompt) < args.min_prompt_chars:
            rejected.append({"url": post_url, "reason": prompt_reason})
            return
        low_value_reason = reject_low_value_prompt(prompt)
        if low_value_reason:
            rejected.append({"url": post_url, "reason": low_value_reason})
            return

        prompt_key = prompt_dedupe_key(prompt)
        if prompt_key in seen_prompt_keys:
            rejected.append({"url": post_url, "reason": "duplicate_prompt"})
            return

        media = media_items(tweet)
        if not media:
            rejected.append({"url": post_url, "reason": "missing_photo_media"})
            return

        status_id = str(tweet["id"])
        author = tweet.get("author") if isinstance(tweet.get("author"), dict) else {}
        author_handle = author.get("userName") or post_url.split("/")[3]
        author_name = author.get("name") or author_handle
        group_id = f"x-{status_id}"
        base_slug = slugify(prompt, f"gpt-image-2-{status_id}")
        image_urls: list[str] = []
        local_images: list[str] = []
        image_dimensions: list[dict[str, str | int]] = []
        pair_records: list[dict[str, Any]] = []

        for image_index, media_item in enumerate(media, start=1):
            pair_id = f"{group_id}-{image_index}"
            if pair_id in seen_pair_ids:
                continue
            image_url = best_media_url(media_item)
            extension = Path(urllib.parse.urlparse(media_item["media_url_https"]).path).suffix or ".jpg"
            pair_slug = f"{base_slug}-{image_index}"
            local_image = f"assets/gpt-image-2-x-discussions/{pair_slug}{extension}"
            if local_image in seen_local_images:
                rejected.append({"url": post_url, "reason": "duplicate_local_image_path"})
                continue
            local_path = ROOT / local_image
            dimensions: dict[str, str | int] | None = None
            if not args.dry_run:
                download(image_url, local_path)
                dimensions = local_image_dimensions(local_image)
            image_urls.append(image_url)
            local_images.append(local_image)
            if dimensions:
                image_dimensions.append(dimensions)
            pair_record = {
                "id": pair_id,
                "slug": pair_slug,
                "source_group": group_id,
                "source_type": "x",
                "post_url": post_url,
                "author_name": author_name,
                "author_handle": author_handle,
                "published_at": published_date(tweet.get("createdAt") or ""),
                "prompt": prompt,
                "prompt_visibility": "visible_in_post",
                "mapping_confidence": "high",
                "model_confidence": "high",
                "notes": f"Prompt and media recovered from the source X post via {source}.",
                "image_url": image_url,
                "local_image": local_image,
            }
            if dimensions:
                pair_record.update(
                    {
                        "image_width": dimensions["width"],
                        "image_height": dimensions["height"],
                        "image_aspect_ratio": dimensions["aspect_ratio"],
                    }
                )
            pair_records.append(pair_record)

        if not pair_records:
            rejected.append({"url": post_url, "reason": "no_new_image_pairs"})
            return

        group_record = {
            "id": group_id,
            "slug": base_slug,
            "source_type": "x",
            "post_url": post_url,
            "author_name": author_name,
            "author_handle": author_handle,
            "published_at": published_date(tweet.get("createdAt") or ""),
            "prompt": prompt,
            "prompt_visibility": "visible_in_post",
            "mapping_confidence": "high",
            "model_confidence": "high",
            "notes": f"Prompt and media recovered from the source X post via {source}.",
            "image_urls": image_urls,
            "local_images": local_images,
        }
        if image_dimensions:
            group_record["image_dimensions"] = image_dimensions
        accepted_groups.append(group_record)
        accepted_pairs.extend(pair_records)
        accepted_urls.add(post_url)
        seen_urls.add(post_url)
        seen_prompt_keys.add(prompt_key)
        seen_pair_ids.update(item["id"] for item in pair_records)
        seen_local_images.update(item["local_image"] for item in pair_records)

    for tweet in request_tweets_by_ids(parse_tweet_ids(args.tweet_ids), reader):
        if len(accepted_groups) >= args.target:
            break
        process_tweet(tweet)

    for base_query in DEFAULT_QUERIES:
        if len(accepted_groups) >= args.target:
            break
        query = (
            f"{base_query} since:{since_search_operator}"
            if since_search_operator and " since:" not in base_query
            else base_query
        )
        cursor = None
        seen_cursors = set()
        for page in range(args.max_pages_per_query):
            if len(accepted_groups) >= args.target:
                break
            data = request_json(query, cursor, reader)
            tweets = data.get("tweets") or []
            if not isinstance(tweets, list) or not tweets:
                break

            for tweet in tweets:
                process_tweet(tweet)

                if len(accepted_groups) >= args.target:
                    break

            cursor = data.get("next_cursor")
            if not data.get("has_next_page") or not isinstance(cursor, str) or not cursor:
                break
            if cursor in seen_cursors:
                break
            seen_cursors.add(cursor)
            time.sleep(0.4)

        if len(accepted_groups) >= args.target:
            break

    summary = {
        "dry_run": args.dry_run,
        "target": args.target,
        "since_date": since_date.date().isoformat() if since_date else None,
        "inspected": inspected,
        "accepted_groups": len(accepted_groups),
        "accepted_pairs": len(accepted_pairs),
        "accepted_urls": [item["post_url"] for item in accepted_groups],
        "rejected_count": len(rejected),
        "rejected_sample": rejected[:80],
    }
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if args.dry_run:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    write_json(VERIFIED_PATH, sort_records([*verified, *accepted_groups]))
    write_json(PAIRS_PATH, sort_records([*pairs, *accepted_pairs]))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if accepted_groups else 2


if __name__ == "__main__":
    raise SystemExit(main())
