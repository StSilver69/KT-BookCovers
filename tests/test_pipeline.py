"""Модульные тесты, не требуют интернета (синтетические фрагменты явно тестовые)."""
import unittest
from src.collect_api import parse_subject
from src.parse_html import parse_html
from src.common import title_key, image_path


class PipelineTests(unittest.TestCase):
    def test_api_filters_missing_cover_and_repeated_work(self):
        item = {"key": "/works/OL1W", "title": "Sample Book", "cover_id": 12}
        payload = {"works": [item, item, {"key": "/works/OL2W", "title": "No cover"}]}
        rows = parse_subject(payload, "mystery")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["label"], "mystery")
        self.assertTrue(rows[0]["source_url"].endswith("/12-M.jpg"))

    def test_html_extracts_unique_works(self):
        html = '<a href="/works/OL1W/name"><b>Example</b> Book</a><a href="/works/OL1W">Again</a><a href="/authors/OL2A">Author</a>'
        rows = parse_html(html)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Example Book")
        self.assertEqual(rows[0]["url"], "https://openlibrary.org/works/OL1W")

    def test_unicode_titles_remain_distinct(self):
        self.assertNotEqual(title_key("Ἰλιάς"), title_key("Ὀδύσσεια"))
        self.assertEqual(title_key(" Pride & Prejudice "), title_key("PRIDE PREJUDICE"))

    def test_file_paths_are_constrained(self):
        with self.assertRaises(ValueError):
            image_path("../../README.md")


if __name__ == "__main__":
    unittest.main()
