"""КТ 1: проверка правил источников для небольшой сетевой демонстрации."""
from src.common import REPORTS, now, write_json
from src.network import robots_allowed

URLS = (
    "https://openlibrary.org/subjects/mystery.json?limit=10",
    "https://openlibrary.org/search?q=subject%3Amystery&page=1",
    "https://covers.openlibrary.org/b/id/8242857-M.jpg",
)


def main(live=False):
    if not live:
        print("Офлайн: см. CARD.md. Для проверки robots.txt запустите sources --live.")
        return
    results = []
    for url in URLS:
        allowed, detail = robots_allowed(url)
        results.append({"url": url, "can_fetch": allowed, "detail": detail})
        print(url, detail)
    write_json(REPORTS / "source_check.json", {"checked_at": now(), "results": results})
    print("robots.txt не заменяет условия пользования; массовая выкачка обложек не выполняется.")


if __name__ == "__main__":
    main()
