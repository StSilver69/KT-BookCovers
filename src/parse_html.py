"""КТ 3: демонстрация HTML-парсинга поисковой страницы Open Library."""
import re
from html.parser import HTMLParser
from urllib.parse import urljoin

from src.common import INTERIM, RAW, REPORTS, now, write_csv, write_json
from src.network import read_cached

URL = "https://openlibrary.org/search?q=subject%3Amystery&page=1"


class BookLinks(HTMLParser):
    """Извлекает ссылки произведений /works/OL...W и их видимые названия."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active = None
        self.chunks = []
        self.rows = {}

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        attrs = dict(attrs)
        href = attrs.get("href", "")
        match = re.match(r"^/works/(OL\d+W)(?:/|\?|$)", href)
        if match:
            self.active = match.group(1)
            self.chunks = []

    def handle_data(self, data):
        if self.active:
            self.chunks.append(data)

    def handle_endtag(self, tag):
        if tag != "a" or not self.active:
            return
        title = " ".join("".join(self.chunks).split())
        if title and len(title) > 1:
            self.rows.setdefault(self.active, {
                "work_key": "/works/" + self.active,
                "title": title,
                "url": urljoin(URL, "/works/" + self.active),
            })
        self.active = None
        self.chunks = []


def parse_html(text):
    parser = BookLinks()
    parser.feed(text)
    return list(parser.rows.values())


def main(live=False):
    text, cached = read_cached(URL, RAW / "html" / "mystery_sample.html", live)
    rows = parse_html(text)
    if not rows:
        raise ValueError("Ссылки на книги не найдены: возможно, изменился HTML или разметка динамическая.")
    write_csv(INTERIM / "books_html_sample.csv", rows, ["work_key", "title", "url"])
    write_json(REPORTS / "manifest_html_sample.json", {
        "source": URL, "records": len(rows), "checked_at": now(), "cached": cached,
        "mode": "html_sample_not_training_data"
    })
    print(f"HTML: {len(rows)} ссылок; результат отдельный, тренировочный индекс не меняется.")


if __name__ == "__main__":
    main()
