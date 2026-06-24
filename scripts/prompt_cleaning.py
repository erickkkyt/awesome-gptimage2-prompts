from __future__ import annotations

import json
import re


PROMPT_POINTERS = "\U0001f447\U0001f53b\u2b07\u2935"
PROMPT_MODIFIERS = "\ufe0e\ufe0f\U0001f3fb\U0001f3fc\U0001f3fd\U0001f3fe\U0001f3ff"
PROMPT_MARKER_RE = re.compile(
    rf"(?:^|\n)\s*(?:"
    rf"(?:gpt[-_ ]?image[-_ ]?2(?:\.\d+)?(?:\s+on\s+@?chatgpt(?:app)?(?:\s+app)?)?\s+)?"
    rf"(?:(?:image\s+generation\s+)?prompt\b|提示词(?:如下)?|プロンプト|프롬프트)"
    rf")\s*(?:[:\uFF1A;\uFF1B.\-]*|[{PROMPT_POINTERS}{PROMPT_MODIFIERS}\s]+)\s*",
    re.IGNORECASE,
)
INLINE_PROMPT_MARKER_RE = re.compile(
    rf"\b(?:gpt[-_ ]?image[-_ ]?2(?:\.\d+)?\s+)?"
    rf"(?:image\s+generation\s+)?prompt\b"
    rf"\s*(?:[:\uFF1A;\uFF1B.\-]+|[{PROMPT_POINTERS}{PROMPT_MODIFIERS}]+)\s*",
    re.IGNORECASE,
)
EXACT_PROMPT_MARKER_RE = re.compile(
    rf"(?:^|\n|\.\s+)(?:here['\u2019]?s|here\s+is)\s+(?:the\s+)?(?:exact\s+)?prompt\b"
    rf"\s*(?:[:\uFF1A;\uFF1B.\-]*|[{PROMPT_POINTERS}{PROMPT_MODIFIERS}\s]+)\s*",
    re.IGNORECASE,
)
GPT_IMAGE_2_SECTION_RE = re.compile(
    r"(?:^|\n)\s*\u25b8\s*GPT\s+Image\s*2\s*\n([\s\S]*?)(?=\n\s*\u25b8\s*(?:MJ|Midjourney)\b|$)",
    re.IGNORECASE,
)
JAPANESE_PROMPT_QUOTE_RE = re.compile(
    r"(?:^|\n|。|\s)(?:まず\s*)?プロンプトが[「\"](?P<prompt>[^」\"]{8,})[」\"]",
    re.IGNORECASE,
)
LEADING_PLATFORM_RE = re.compile(
    r"^\s*(?:gpt[-_ ]?image[-_ ]?2(?:\.\d+)?\s+)?"
    r"(?:on\s+@?chatgpt(?:app)?(?:\s+app)?|via\s+chatgpt|via\s+gpt|"
    r"chatgpt(?:app)?\s+prompt)"
    r"\s*[:;\uFF1A\uFF1B.\-]*\s*",
    re.IGNORECASE,
)
LEADING_HANDLE_RE = re.compile(
    r"^\s*(?:on|via|sur|em|en|no|在)\s+@\S+"
    r"(?:\s*(?:\n|$)|\s+(?=(?:prompt|just\s+upload)\b))",
    re.IGNORECASE,
)
LEADING_THANKS_RE = re.compile(
    r"^\s*(?:huge\s+)?thanks\s+to\s+@\w+\s+for\s+the\s+prompt!?\s*[^A-Za-z0-9\u3400-\u9fff]*\s*",
    re.IGNORECASE,
)
LEADING_OR_EVEN_TOOL_RE = re.compile(
    r"^\s*or\s+even\s+@\w+\s*",
    re.IGNORECASE,
)
PROMPT_BELOW_INTRO_RE = re.compile(
    r"^\s*(?:just\s+upload\b[\s\S]{0,240}?\bprompt\s+below\.?|use\s+the\s+prompt\s+below\.?)\s*",
    re.IGNORECASE,
)
LEADING_PASTE_PROMPT_RE = re.compile(
    rf"^\s*paste\s+my\s+prompt\s+add\s+your\s+image\s+prompt\s*"
    rf"(?:[:\uFF1A;\uFF1B.\-]*|[{PROMPT_POINTERS}{PROMPT_MODIFIERS}\s]+)\s*",
    re.IGNORECASE,
)
LEADING_PASTE_ADD_IMAGE_RE = re.compile(
    r"^\s*paste\s+my\s+prompt\s+add\s+your\s+image\s*",
    re.IGNORECASE,
)
LEADING_VIRAL_RE = re.compile(
    r"^\s*(?:this\s+)?(?:prompt\s+)?is\s+going\s+insanely\s+viral\s+right\s+now\.?\s*",
    re.IGNORECASE,
)
LEADING_OUTPUTS_CONTEXT_RE = re.compile(
    r"^\s*offering\s+two\s+different\s+outputs\..*?\bPYTHON_SCENE_GRAPH\b",
    re.IGNORECASE | re.DOTALL,
)
LEADING_CHATGPT_UPLOAD_STEPS_RE = re.compile(
    r"^\s*1\.\s*open\s+chat\s*gpt\s*"
    r"(?:\n|\s)+2\.\s*upload\s+your\s+image\s*"
    r"(?:\n|\s)+3\.\s*paste\s+prompt\s*",
    re.IGNORECASE,
)
LEADING_PROMPT_RE = re.compile(
    rf"^\s*(?:image\s+generation\s+)?prompt\b"
    rf"\s*(?:[:\uFF1A;\uFF1B.\-]*|[{PROMPT_POINTERS}{PROMPT_MODIFIERS}\s]+)\s*",
    re.IGNORECASE,
)
LEADING_POINTER_RE = re.compile(
    rf"^\s*[{PROMPT_POINTERS}{PROMPT_MODIFIERS}]+\s*",
    re.IGNORECASE,
)
PROMPT_MARKER_AT_END_RE = re.compile(
    rf"\bprompt\b\s*(?:[:\uFF1A;\uFF1B.\-]*|[{PROMPT_POINTERS}{PROMPT_MODIFIERS}\s]+)\s*$",
    re.IGNORECASE,
)
STANDALONE_PROMPT_LABEL_RE = re.compile(
    r"\n\s*(?:prompt|提示词)\s*[:\uFF1A;\uFF1B]\s*(?=\n|\()",
    re.IGNORECASE,
)
LEADING_BLOCKQUOTE_RE = re.compile(r"(?m)^\s*>\s*")
TRAILING_FREE_GUIDE_RE = re.compile(
    r"\n\s*(?:\U0001f381\s*)?[^\n]*(?:ChatGPT|提示|подсказ|invite|prompt|プロンプト|프롬프트)"
    r"[^\n]*(?:free|免费|gratuit|бесплат|gratis|無料|무료|guide|指南|руковод|guia|ガイド|가이드)[^\n]*$",
    re.IGNORECASE,
)
TRAILING_AVAILABLE_RE = re.compile(
    r"\n\s*(?:\U0001f517\s*)?(?:available|disponible|доступ|disponível|利用可能|使用可能|사용 가능)"
    r"[^\n]*(?:\n\s*(?:#[^\s#]+\s*){1,12})?$",
    re.IGNORECASE,
)
TRAILING_MADE_WITH_RE = re.compile(
    r"\n\s*(?:\U0001f517\s*)?(?:made with|réalisé avec|fait avec|сделано|feito com|"
    r"作成|生成|만든)"
    r"[^\n]*(?:GPT\s*Image\s*2|ChatGPT|DomoAI|PopcraftAI|#)[^\n]*"
    r"(?:\n\s*(?:#[^\s#]+\s*){1,12})?$",
    re.IGNORECASE,
)
TRAILING_SHELL_PATTERNS = [
    TRAILING_FREE_GUIDE_RE,
    re.compile(r"\n\s*Save it now!\s*\n\s*Link in (?:the )?comments below.*$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*Link in (?:the )?comments below.*$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*Let['\u2019]s dive into the discussion!.*$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*What are your thoughts\?.*$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*Any themes you['\u2019]d want me to try next\?.*$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*Curious to hear your ideas\.?$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*Hope it['\u2019]s not nerfed after full launch\.?$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*I['\u2019]d love to see what you got\.?$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*Y['\u2019]?all shouldn['\u2019]?t have given me gpt image 2\.?$", re.IGNORECASE | re.DOTALL),
    TRAILING_AVAILABLE_RE,
    TRAILING_MADE_WITH_RE,
    re.compile(r"\n\s*GPT\s+Image\s*2(?:\.\d+)?\s+is\s+on\s+top\..*$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*The gap is not small\..*$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*Try it yourself\..*$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\n\s*Repost\b.*$", re.IGNORECASE | re.DOTALL),
    re.compile(r"\s+And got these\s*$", re.IGNORECASE),
    re.compile(r"\n\s*(?:@[\w.]+\s*)+(?:#[^\s#]+\s*){1,12}$", re.IGNORECASE),
    re.compile(r"\n\s*(?:@[\w.]+\s*)+$", re.IGNORECASE),
    re.compile(r"\n\s*#[^\n]*#chatgpt[^\n]*$", re.IGNORECASE),
]
TRAILING_HASHTAG_BLOCK_RE = re.compile(
    r"\s+(?P<tags>(?:#[^\s#]+(?:\s+|$)){1,12})$",
    re.IGNORECASE,
)
SOCIAL_HASHTAG_HINTS = (
    "#aiart",
    "#domoai",
    "#popcraftai",
    "#polloai",
    "#gptimage",
    "#gptimage2",
    "#gptimg",
    "#gpt_image",
    "#gpt-image",
    "#y2k",
    "#coffead",
    "#reklam",
    "#ポスターデザイン",
)
QUOTE_PAIRS = {
    '"': ('"',),
    "'": ("'",),
    "\u201c": ("\u201d", "\u201c"),
    "\u201d": ("\u201d",),
}


def normalize_text(value: str) -> str:
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = re.sub(r"https://t\.co/\S+", "", value)
    value = re.sub(r"[ \t]+\n", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def _cut_to_prompt_body(value: str) -> str:
    gpt_image_2_section_match = GPT_IMAGE_2_SECTION_RE.search(value)
    if gpt_image_2_section_match:
        return gpt_image_2_section_match.group(1)

    for match in PROMPT_MARKER_RE.finditer(value):
        prefix = value[: match.start()].strip()
        marker_text = match.group(0)
        if not prefix:
            return value[match.end() :]

        compact_prefix = " ".join(prefix.lower().split())
        if len(compact_prefix) <= 220 and any(
            label in marker_text for label in ("提示词", "プロンプト", "프롬프트")
        ):
            return value[match.end() :]

        if len(compact_prefix) <= 180 and (
            "chatgpt" in compact_prefix
            or "gpt image 2" in compact_prefix
            or "gpt-image-2" in compact_prefix
            or "gpt_image2" in compact_prefix
        ):
            return value[match.end() :]

    for match in EXACT_PROMPT_MARKER_RE.finditer(value):
        prefix = value[: match.start()].strip()
        compact_prefix = " ".join(prefix.lower().split())
        if len(compact_prefix) <= 320 and (
            "chatgpt" in compact_prefix
            or "gpt image 2" in compact_prefix
            or "gpt-image-2" in compact_prefix
            or "nano banana" in compact_prefix
            or "midjourney" in compact_prefix
            or "look at the difference" in compact_prefix
        ):
            return value[match.end() :]

    for match in INLINE_PROMPT_MARKER_RE.finditer(value):
        prefix = value[: match.start()].strip()
        if not prefix:
            return value[match.end() :]

        compact_prefix = " ".join(prefix.lower().split())
        if len(compact_prefix) <= 320 and (
            "chatgpt" in compact_prefix
            or "gpt image 2" in compact_prefix
            or "gpt-image-2" in compact_prefix
            or "gpt_image2" in compact_prefix
            or "midjourney" in compact_prefix
            or "nano banana" in compact_prefix
            or re.search(r"@\w+", compact_prefix)
        ):
            return value[match.end() :]

    japanese_prompt_quote_match = JAPANESE_PROMPT_QUOTE_RE.search(value)
    if japanese_prompt_quote_match:
        prefix = value[: japanese_prompt_quote_match.start()].strip()
        compact_prefix = " ".join(prefix.lower().split())
        if len(compact_prefix) <= 260 and (
            "gpt" in compact_prefix
            or "すっげー" in compact_prefix
            or "うわさ" in compact_prefix
        ):
            return japanese_prompt_quote_match.group("prompt")

    return value


def _strip_leading_shell(value: str) -> str:
    previous = None
    current = value
    while current != previous:
        previous = current
        current = LEADING_THANKS_RE.sub("", current, count=1)
        current = LEADING_OR_EVEN_TOOL_RE.sub("", current, count=1)
        current = LEADING_HANDLE_RE.sub("", current, count=1)
        current = LEADING_PLATFORM_RE.sub("", current, count=1)
        current = LEADING_VIRAL_RE.sub("", current, count=1)
        current = LEADING_OUTPUTS_CONTEXT_RE.sub("PYTHON_SCENE_GRAPH", current, count=1)
        current = LEADING_CHATGPT_UPLOAD_STEPS_RE.sub("", current, count=1)
        current = LEADING_PASTE_ADD_IMAGE_RE.sub("", current, count=1)
        current = LEADING_PASTE_PROMPT_RE.sub("", current, count=1)
        current = PROMPT_BELOW_INTRO_RE.sub("", current, count=1)
        current = LEADING_PROMPT_RE.sub("", current, count=1)
        current = LEADING_POINTER_RE.sub("", current, count=1)
        current = LEADING_BLOCKQUOTE_RE.sub("", current)
        current = normalize_text(current)
    return current


def _extract_json_prompt(value: str) -> str:
    stripped = value.strip()
    if not stripped.startswith("{"):
        return value

    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError:
        return value

    if not isinstance(payload, dict) or not isinstance(payload.get("prompt"), str):
        return value

    prompt = normalize_text(payload["prompt"])
    aspect_ratio = payload.get("aspect_ratio") or payload.get("aspectRatio")
    if (
        isinstance(aspect_ratio, str)
        and aspect_ratio.strip()
        and "aspect ratio" not in prompt.lower()
    ):
        prompt = f"{prompt.rstrip()} Aspect ratio: {aspect_ratio.strip()}."
    return prompt


def _strip_trailing_shell(value: str) -> str:
    current = value
    for pattern in TRAILING_SHELL_PATTERNS:
        current = pattern.sub("", current)
    return current


def _strip_trailing_social_hashtags(value: str) -> str:
    match = TRAILING_HASHTAG_BLOCK_RE.search(value)
    if not match:
        return value

    tags = match.group("tags").lower()
    if any(hint in tags for hint in SOCIAL_HASHTAG_HINTS):
        return value[: match.start()].rstrip()

    return value


def _strip_prompt_labels(value: str) -> str:
    return STANDALONE_PROMPT_LABEL_RE.sub("\n\n", value)


def _strip_outer_quotes(value: str) -> str:
    stripped = value.strip()
    if len(stripped) < 2:
        return stripped

    closings = QUOTE_PAIRS.get(stripped[0])
    closing = next((quote for quote in closings or () if stripped.endswith(quote)), None)
    if (
        closing
        and f"{closing}\n\n" not in stripped[1:-1]
        and f"\n\n{stripped[0]}" not in stripped[1:-1]
    ):
        return stripped[1:-1].strip()

    return stripped


def clean_social_prompt_shell(value: str) -> str:
    current = normalize_text(value)
    current = _cut_to_prompt_body(current)
    current = _strip_leading_shell(current)
    current = _extract_json_prompt(current)
    current = _strip_prompt_labels(current)
    current = _strip_trailing_shell(current)
    current = _strip_trailing_social_hashtags(current)
    current = _strip_outer_quotes(current)
    return normalize_text(current)


def is_prompt_marker_without_body(value: str) -> bool:
    current = normalize_text(value)
    if not PROMPT_MARKER_AT_END_RE.search(current):
        return False

    compact = " ".join(current.lower().split())
    return "upload" in compact and len(compact) <= 160


def is_unrecoverable_social_caption(value: str) -> bool:
    compact = " ".join(normalize_text(value).lower().split())

    if re.fullmatch(r"(?:in\s+)?comments?\.?", compact):
        return True

    if "link in the comments below" in compact or "link in comments below" in compact:
        return True

    if "prompts are already divided into many groups" in compact:
        return True

    if re.search(r"\bchatgpt\s+prompts?\b", compact) and re.search(
        r"\b(?:free|guide|links?|comments?)\b", compact
    ):
        return True

    if "save it now" in compact and "comments below" in compact:
        return True

    if "not me trying gpt image 2" in compact:
        return True

    if re.search(r"\bfull\s+(?:negative\s+)?prompt\s+in\s+(?:the\s+)?comments?\b", compact):
        return True

    if re.search(r"\bfull\s+(?:original\s+)?prompt\s+below\s*$", compact):
        return True

    if "prompt below" in compact and "drop your results" in compact:
        return True

    if compact.startswith("then i gave it image prompt") and "created an image" in compact:
        return True

    return False
