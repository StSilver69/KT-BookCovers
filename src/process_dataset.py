"""КТ 5: очистка, дедупликация, баланс и стратифицированное разбиение."""

import pandas as pd
from sklearn.model_selection import train_test_split

from src.collect_images import inspect_image
from src.common import (FIELDS, INDEX, LABELS, PROCESSED, REPORTS, SEED,
                        image_path, normalize_text, now, title_key, write_json)


def process():
    if not INDEX.is_file():
        raise FileNotFoundError("Нет data/interim/images_index.csv. Распакуйте локальный комплект данных.")
    df = pd.read_csv(INDEX, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = set(FIELDS) - set(df)
    if missing:
        raise ValueError(f"В индексе отсутствуют столбцы: {sorted(missing)}")
    df = df[list(FIELDS)].copy()
    if df.empty:
        raise ValueError("Индекс пуст: обработка остановлена, готовый датасет не перезаписан.")
    steps, removed = [], {}
    before = len(df)

    def log(name, data, reason=None):
        n = len(data)
        if reason:
            removed[reason] = steps[-1]["строк"] - n
        steps.append({"шаг": name, "строк": n})
        print(f"{name:<47} {n:>5}")
        return data

    log("Загружено из images_index.csv", df)
    for col in FIELDS:
        df[col] = df[col].map(normalize_text)
    df["label"] = df["label"].str.lower().str.replace("_", "-", regex=False).str.replace(" ", "-", regex=False)
    df = log("После проверки обязательных полей", df[
        df["file"].ne("") & df["source_url"].str.startswith(("https://", "http://"))
        & df["label"].isin(LABELS) & df["title"].ne("")
    ].copy(), "некорректные_поля")
    # Физическая проверка, декодирование и хеширование всех доступных изображений.
    hashes = []
    for rel in df["file"]:
        try:
            status, sha = inspect_image(image_path(rel))
        except ValueError:
            status, sha = "invalid_path", None
        hashes.append(sha if status == "ok" else None)
    df["_sha"] = hashes
    df = log("После проверки файлов", df[df["_sha"].notna()].copy(), "некорректные_файлы")
    df = log("После дедупликации по пути и URL",
             df.drop_duplicates("file").drop_duplicates("source_url").copy(), "повторы_пути_или_url")
    df = log("После дедупликации по SHA-256", df.drop_duplicates("_sha").copy(), "одинаковые_файлы")
    df["_title"] = df["title"].map(title_key)
    # Одинаковые названия не гарантируют одинаковое произведение.
    # Конфликт меток исключаем полностью; внутри класса оставляем первую запись.
    conflicts = df[df["_title"].ne("")].groupby("_title")["label"].nunique()
    conflict_keys = set(conflicts[conflicts > 1].index)
    conflict_titles = sorted(df.loc[df["_title"].isin(conflict_keys), "title"].unique().tolist())
    df = log("После удаления конфликтующих меток",
             df[~df["_title"].isin(conflict_keys)].copy(), "конфликт_меток")
    keep = df["_title"].eq("") | ~df["_title"].duplicated(keep="first")
    df = log("После дедупликации по названию", df[keep].copy(), "повторы_названия")
    counts = df["label"].value_counts()
    if set(counts.index) != set(LABELS) or counts.min() < 7:
        raise ValueError(f"Недостаточно данных для 5 классов и стратификации: {counts.to_dict()}")
    imbalance_before = float(counts.max() / counts.min())
    cap = int(counts.min() * 3)
    df = df.sample(frac=1, random_state=SEED).reset_index(drop=True)
    df = log("После контроля баланса", df[df.groupby("label").cumcount() < cap].reset_index(drop=True),
             "ограничение_крупных_классов")
    train, temp = train_test_split(df, test_size=0.30, random_state=SEED, stratify=df["label"])
    val, test = train_test_split(temp, test_size=0.50, random_state=SEED, stratify=temp["label"])
    df["split"] = ""
    for part, name in [(train, "train"), (val, "val"), (test, "test")]:
        df.loc[part.index, "split"] = name
    df = df[list(FIELDS) + ["split"]]
    if any(set(g["label"]) != set(LABELS) for _, g in df.groupby("split")):
        raise ValueError("Не все классы представлены в каждом split.")
    return df, steps, removed, before, imbalance_before, conflict_titles


def summarize(df):
    counts = df["label"].value_counts()
    splits = df["split"].value_counts()
    tab = pd.crosstab(df["label"], df["split"]).reindex(columns=["train", "val", "test"])
    return {
        "записей": len(df), "столбцов": len(df.columns), "полных_дублей": int(df.duplicated().sum()),
        "полнота_%": round(float((df.notna() & df.ne("")).mean().mean() * 100), 1),
        "классов": len(counts), "баланс_макс_мин": round(float(counts.max() / counts.min()), 3),
        "распределение": {k: int(v) for k, v in counts.sort_index().items()},
        "пропуски": {k: int(v) for k, v in (df.isna() | df.eq("")).sum().items() if v},
        "split": {name: int(splits[name]) for name in ("train", "val", "test")},
        "классы_по_split": {label: {name: int(row[name]) for name in tab.columns}
                            for label, row in tab.iterrows()},
    }


def quality_md(report):
    q = report["итог"]
    lines = ["# Отчёт о качестве датасета", "", "## Итоговые показатели", "",
             f"- Вход: **{report['собрано_до_обработки']['images_index']}** записей.",
             f"- Выход: **{q['записей']}** записей, **{q['классов']}** классов.",
             f"- Полнота: **{q['полнота_%']:.1f}%**; полных дублей: **{q['полных_дублей']}**.",
             f"- Дисбаланс max/min: **{q['баланс_макс_мин']:.3f}:1**.",
             "", "## Очистка", "", "| Шаг | Строк |", "|---|---:|"]
    lines += [f"| {s['шаг']} | {s['строк']} |" for s in report["шаги"]]
    lines += ["", "## По классам и выборкам", "", "| Класс | Всего | Train | Val | Test |",
              "|---|---:|---:|---:|---:|"]
    for label, cnt in q["распределение"].items():
        s = q["классы_по_split"][label]
        lines.append(f"| {label} | {cnt} | {s['train']} | {s['val']} | {s['test']} |")
    s = q["split"]
    lines += [f"| **Итого** | **{q['записей']}** | **{s['train']}** | **{s['val']}** | **{s['test']}** |",
              "", "## Решения", ""]
    lines += [f"- **{k}:** {v}" for k, v in report["решения"].items()]
    lines += ["", "## Ограничения", "",
              "- Название — приближённый идентификатор: одинаковые названия могут относиться к разным книгам.",
              "- Метки получены из тематических разделов, а не экспертной ручной разметкой; темы пересекаются.",
              "- Объём подходит для пилотного эксперимента с transfer learning, но точность модели ещё не измерялась.",
              "- Один каталог и небольшая выборка ограничивают обобщаемость. Нет гарантии отсутствия визуально похожих обложек.",
              "", "Источник: локальный images_index.csv и сохранённые изображения. Отчёт строится автоматически.", ""]
    return "\n".join(lines)


def main():
    df, steps, removed, before, imbalance, conflicts = process()
    q = summarize(df)
    report = {
        "собрано_до_обработки": {"images_index": before},
        "шаги": steps, "итог": q, "после_обработки": q, "удалено": removed, "дата": now(),
        "решения": {
            "дубликаты": "Проверка пути, URL, SHA-256; Unicode-нормализация названий. Одинаковые названия внутри класса — консервативно оставлена первая запись.",
            "конфликт_меток": "Исключены все записи с одинаковым нормализованным названием в разных классах: " + (", ".join(conflicts) or "нет"),
            "label": "Невалидные и отсутствующие метки исключены, значения не выдумываются.",
            "баланс": f"До ограничения max/min={imbalance:.3f}; порог 3:1. Удалено по балансу: {removed['ограничение_крупных_классов']}.",
            "split": "Двухэтапное стратифицированное разбиение 70/15/15, random_state=42; после очистки."
        }
    }
    PROCESSED.mkdir(parents=True, exist_ok=True)
    # Не трогаем существующий результат до успешного расчёта.
    df.to_parquet(PROCESSED / "dataset.parquet.tmp", engine="pyarrow", index=False)
    df.to_csv(PROCESSED / "dataset.csv.tmp", index=False, encoding="utf-8")
    for name in ("dataset.parquet", "dataset.csv"):
        (PROCESSED / (name + ".tmp")).replace(PROCESSED / name)
    write_json(REPORTS / "quality.json", report)
    (REPORTS / "QUALITY.md").write_text(quality_md(report), encoding="utf-8")
    print("\nКлассы по выборкам (количество):")
    print(pd.crosstab(df["label"], df["split"]).reindex(columns=["train", "val", "test"]))
    print("\nДоли классов по выборкам:")
    print(pd.crosstab(df["label"], df["split"], normalize="columns").round(3))
    print(f"\nГотово: {len(df)} записей; отчёты quality.json и QUALITY.md.")


if __name__ == "__main__":
    main()
