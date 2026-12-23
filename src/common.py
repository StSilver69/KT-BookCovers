"""Пути, настройки и общие функции конвейера."""

import csv
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
INDEX = INTERIM / "images_index.csv"
LABELS = ("mystery", "science-fiction", "romance", "history", "poetry")
FIELDS = ("file", "label", "title", "source_url")
SEED = 42
MIN_SIDE = 100


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def title_key(text):
    """Unicode-aware: не уничтожает греческие и другие некириллические буквы."""
    return "".join(c for c in unicodedata.normalize("NFKC", str(text)).casefold()
                   if c.isalnum())


def image_path(relative):
    """Разрешаем только реальные пути внутри data/raw/images."""
    base = (RAW / "images").resolve()
    path = (RAW / str(relative)).resolve()
    if not path.is_relative_to(base):
        raise ValueError(f"Недопустимый путь изображения: {relative}")
    return path


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def normalize_text(value):
    return re.sub(r"\s+", " ", str(value)).strip()
