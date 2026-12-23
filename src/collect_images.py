"""КТ 4: проверка локальных изображений и манифеста.

Сохранённые в исходном архиве обложки не скачиваются повторно.
Для нового массового сбора нужно законное локальное сырьё, а не обход Covers API.
"""

import hashlib
from collections import Counter
import csv

from PIL import Image, UnidentifiedImageError

from src.common import FIELDS, INDEX, LABELS, MIN_SIDE, REPORTS, image_path, now, write_json


def inspect_image(path):
    if not path.is_file():
        return "missing", None
    try:
        with Image.open(path) as im:
            if im.format not in {"JPEG", "PNG"}:
                return "format", None
            if min(im.size) < MIN_SIDE:
                return "small", None
            im.verify()
        with Image.open(path) as im:
            im.load()
        return "ok", hashlib.sha256(path.read_bytes()).hexdigest()
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        return "invalid", None


def main():
    if not INDEX.is_file():
        raise FileNotFoundError("Нет data/interim/images_index.csv. Распакуйте локальный комплект данных.")
    with INDEX.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or not set(FIELDS).issubset(rows[0]):
        raise ValueError("Индекс пуст или имеет неверную схему.")
    issues, classes = Counter(), Counter()
    paths, hashes = set(), set()
    for row in rows:
        try:
            path = image_path(row["file"])
            status, sha = inspect_image(path)
        except ValueError:
            status, sha = "invalid_path", None
        if status != "ok":
            issues[status] += 1
            continue
        if path in paths or sha in hashes:
            issues["duplicate"] += 1
            continue
        paths.add(path)
        hashes.add(sha)
        classes[row["label"]] += 1
    manifest = {
        "source": "https://openlibrary.org",
        "cover_source": "https://covers.openlibrary.org/b/id/",
        "snapshot_date": "2026-12-16 (по исходной карточке датасета)",
        "verified_at": now(),
        "mode": "local_snapshot_audit",
        "index_records": len(rows),
        "valid_unique_files": len(paths),
        "distribution": dict(sorted(classes.items())),
        "issues": dict(issues),
        "original_download_attempts": None,
        "note": "Сырьё из предоставленного архива; число сетевых попыток и причины отсева до индекса не подтверждены журналом."
    }
    write_json(REPORTS / "manifest_images.json", manifest)
    print(f"Медиа: {len(paths)}/{len(rows)} корректных уникальных изображений.")
    print("Классы:", dict(classes), "| Проблемы:", dict(issues))
    if issues or set(classes) != set(LABELS):
        raise ValueError("Есть ошибки в локальном наборе; см. reports/manifest_images.json.")


if __name__ == "__main__":
    main()
