"""КТ 2: демонстрация разбора Subjects API (не массовая выгрузка)."""
import json

from src.common import INTERIM, RAW, REPORTS, now, write_json
from src.network import read_cached

URL = "https://openlibrary.org/subjects/mystery.json?limit=10"


def parse_subject(payload, label):
    works = payload.get("works")
    if not isinstance(works, list):
        raise ValueError("Ответ Subjects API не содержит список works.")
    records = []
    seen = set()
    for work in works:
        key, title, cover_id = work.get("key"), work.get("title"), work.get("cover_id")
        if not (key and title and isinstance(cover_id, int) and cover_id > 0) or key in seen:
            continue
        seen.add(key)
        records.append({"work_key": key, "title": title.strip(), "label": label,
                        "source_url": f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg"})
    return records


def main(live=False):
    text, cached = read_cached(URL, RAW / "api" / "mystery_sample.json", live)
    rows = parse_subject(json.loads(text), "mystery")
    if not rows:
        raise ValueError("В ответе нет подходящих работ с обложками.")
    write_json(INTERIM / "books_api_sample.json", rows)
    write_json(REPORTS / "manifest_api_sample.json", {
        "source": URL, "records": len(rows), "checked_at": now(), "cached": cached,
        "mode": "metadata_sample_not_training_data"
    })
    print(f"API: {len(rows)} записей; результат отдельный, тренировочный индекс не меняется.")


if __name__ == "__main__":
    main()
