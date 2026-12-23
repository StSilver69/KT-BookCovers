"""Проверка согласованности Parquet, CSV, quality.json и локальных изображений."""
import json

import pandas as pd

from src.collect_images import inspect_image
from src.common import FIELDS, LABELS, PROCESSED, REPORTS, image_path, title_key
from src.process_dataset import summarize


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    df = pd.read_parquet(PROCESSED / "dataset.parquet")
    csv = pd.read_csv(PROCESSED / "dataset.csv", dtype=str, keep_default_na=False)
    pd.testing.assert_frame_equal(df, csv, check_dtype=False)
    report = json.loads((REPORTS / "quality.json").read_text(encoding="utf-8"))
    require(list(df.columns) == list(FIELDS) + ["split"], "Неверная схема датасета.")
    require(summarize(df) == report["итог"] == report["после_обработки"], "Отчёт не соответствует датасету.")
    require(report["собрано_до_обработки"]["images_index"] - sum(report["удалено"].values()) == len(df),
            "Нарушена арифметика отсева.")
    require(not df.duplicated("file").any() and not df.duplicated("source_url").any(), "Дубли путей или URL.")
    keys = df["title"].map(title_key)
    require(not keys[keys.ne("")].duplicated().any(), "Дубли нормализованных названий.")
    require(set(df["split"]) == {"train", "val", "test"}, "Неверные split.")
    require(all(set(group["label"]) == set(LABELS) for _, group in df.groupby("split")), "Пропущен класс в split.")
    hashes = set()
    for path in df["file"]:
        status, sha = inspect_image(image_path(path))
        require(status == "ok" and sha not in hashes, f"Некорректное или повторное изображение: {path}")
        hashes.add(sha)
    print(f"Проверка пройдена: {len(df)} строк, {len(hashes)} уникальных изображений, 5 классов.")
    print("CSV = Parquet = quality.json; каждый split содержит все классы.")
    print(df.head(3).to_string(index=False))


if __name__ == "__main__":
    main()
