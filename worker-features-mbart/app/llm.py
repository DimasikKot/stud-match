import json
import os
import re
import threading

import torch
from app.config import settings
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

MODEL_VERSION = f"mbart_pos|{settings.MBART_MODEL_PATH}|v2"

llm: dict = {}
gpu_lock = threading.Lock()


def _model_path() -> str:
    path = settings.MBART_MODEL_PATH
    if os.path.isabs(path):
        return path
    return os.path.normpath(os.path.join(os.path.dirname(__file__), "..", path))


def load_model() -> None:
    model_path = _model_path()
    print(f"[features-mbart] loading model from {model_path}", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    if settings.MBART_SRC_LANG and hasattr(tokenizer, "src_lang"):
        tokenizer.src_lang = settings.MBART_SRC_LANG

    model = AutoModelForSeq2SeqLM.from_pretrained(
        model_path,
        dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        device_map="cuda:0" if torch.cuda.is_available() else "cpu",
    )
    model.eval()

    llm["tokenizer"] = tokenizer
    llm["model"] = model
    if torch.cuda.is_available():
        print(
            f"[features-mbart] model loaded, VRAM {torch.cuda.memory_allocated() / 1024**3:.2f} GB",
            flush=True,
        )
    else:
        print("[features-mbart] model loaded on CPU", flush=True)


def unload_model() -> None:
    llm.clear()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def is_loaded() -> bool:
    return "model" in llm


def _normalize_tag(raw: str) -> str:
    tag = raw.strip().strip("<>").strip("/:-")
    tag = re.sub(r"\s+", " ", tag)
    return tag[:64]


def _add_tag(tags: set[str], raw: str) -> None:
    tag = _normalize_tag(raw)
    if tag and not tag.lower() in {"o", "b", "i", "u", "l"}:
        tags.add(tag.lower())


def _extract_angle_brackets(text: str) -> set[str]:
    tags = set()
    for match in re.finditer(r"<\s*([A-Za-zА-Яа-я_][A-Za-zА-Яа-я_0-9\-]*)\s*>", text):
        _add_tag(tags, match.group(1))
    return tags


def _extract_slash_tags(text: str) -> set[str]:
    tags = set()
    for match in re.finditer(r"\b[\wА-Яа-яёЁ-]+/([A-ZА-ЯЁ_][A-ZА-ЯЁ_0-9\-]*)\b", text):
        _add_tag(tags, match.group(1))
    return tags


def _extract_bio_tags(text: str) -> set[str]:
    tags = set()
    for match in re.finditer(
        r"\b([BIOU])[-_]([A-Za-zА-Яа-я_][A-Za-zА-Яа-я_0-9\-]*)\b", text
    ):
        prefix, tag = match.groups()
        if prefix in {"B", "I", "U", "L"}:
            _add_tag(tags, tag)
    return tags


def _extract_json_tags(text: str) -> set[str]:
    tags = set()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            for key in data.keys():
                _add_tag(tags, str(key))
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, str):
                    _add_tag(tags, item)
    except (json.JSONDecodeError, TypeError):
        pass
    return tags


def _extract_line_tags(text: str) -> set[str]:
    tags = set()
    for line in text.splitlines():
        line = line.strip().strip(".,;:")
        if not line:
            continue
        parts = re.split(r"[\s,;]+", line)
        for part in parts:
            part = part.strip("<>()[]{}\"'")
            if part and len(part) <= 64:
                _add_tag(tags, part)
    return tags


def extract_tags(predicted_text: str) -> list[str]:
    tags = set()
    tags.update(_extract_json_tags(predicted_text))
    tags.update(_extract_angle_brackets(predicted_text))
    tags.update(_extract_slash_tags(predicted_text))
    tags.update(_extract_bio_tags(predicted_text))

    if not tags:
        tags.update(_extract_line_tags(predicted_text))

    return sorted(tags)


DEFAULT_CATEGORY = "прочее"
_CATEGORY_LINE_RE = re.compile(r"^([^:：]{1,64}?)\s*[:：]\s*(.*)$")


def _normalize_category(raw: str) -> str:
    category = raw.strip().strip("<>().,;:")
    category = re.sub(r"\s+", " ", category)
    return category[:64].lower()


def _normalize_item(raw: str) -> str:
    item = raw.strip().strip("<>()[]{}\"'.,;:")
    return _normalize_tag(item).lower()


def _is_tag(tag: str) -> bool:
    return bool(tag) and tag not in {"o", "b", "i", "u", "l"}


def _add_category_tag(
    categories: dict[str, list[str]], category: str, raw: str
) -> None:
    tag = _normalize_item(raw)
    if not _is_tag(tag):
        return
    bucket = categories.setdefault(category, [])
    if tag not in {existing.lower() for existing in bucket}:
        bucket.append(tag)


def _json_categories(text: str) -> dict[str, list[str]] | None:
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict) or not data:
        return None
    categories: dict[str, list[str]] = {}
    for raw_category, raw_items in data.items():
        category = _normalize_category(str(raw_category))
        if not category:
            continue
        if isinstance(raw_items, str):
            items = [raw_items]
        elif isinstance(raw_items, list):
            items = [item for item in raw_items if isinstance(item, str)]
        else:
            continue
        for item in items:
            _add_category_tag(categories, category, item)
    return categories or None


def extract_chunk_categories_text(predicted_text: str) -> dict[str, list[str]]:
    json_categories = _json_categories(predicted_text)
    if json_categories:
        return json_categories
    categories: dict[str, list[str]] = {}
    plain_lines: list[str] = []

    for raw_line in predicted_text.splitlines():
        line = raw_line.strip().strip("*#>-•").strip()
        if not line:
            continue
        match = _CATEGORY_LINE_RE.match(line)
        if match:
            category = _normalize_category(match.group(1))
            items = [
                part for part in re.split(r"[,;•]+", match.group(2)) if part.strip()
            ]
            if category and items:
                for item in items:
                    _add_category_tag(categories, category, item)
                continue
        plain_lines.append(line)

    if plain_lines:
        if not categories:
            for tag in extract_tags(predicted_text):
                _add_category_tag(categories, DEFAULT_CATEGORY, tag)
        else:
            tags = set()
            for line in plain_lines:
                for part in re.split(r"[,;•]+", line):
                    part = part.strip()
                    if part:
                        tags.add(_normalize_item(part))
            for tag in sorted(tags):
                if _is_tag(tag):
                    _add_category_tag(categories, DEFAULT_CATEGORY, tag)

    return categories


def predict_chunk(chunk: str) -> str:
    tokenizer, model = llm["tokenizer"], llm["model"]

    if settings.MBART_SRC_LANG and hasattr(tokenizer, "src_lang"):
        tokenizer.src_lang = settings.MBART_SRC_LANG

    inputs = tokenizer(
        chunk,
        return_tensors="pt",
        max_length=settings.MBART_MAX_INPUT_LENGTH,
        truncation=True,
    ).to(model.device)

    with gpu_lock, torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=settings.MBART_MAX_NEW_TOKENS,
            num_beams=settings.MBART_NUM_BEAMS,
            early_stopping=True,
        )

    predicted = tokenizer.decode(output[0], skip_special_tokens=True)
    print(f"[features-mbart] raw prediction: {predicted}", flush=True)
    return predicted


def extract_chunk_categories(chunk: str) -> dict[str, list[str]]:
    predicted = predict_chunk(chunk)
    categories = extract_chunk_categories_text(predicted)
    print(
        f"[features-mbart] categories: {json.dumps(categories, ensure_ascii=False)}",
        flush=True,
    )
    return categories
