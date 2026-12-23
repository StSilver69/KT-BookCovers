"""Ограниченная сетевая демонстрация: robots.txt, кеш, пауза и повтор 429/5xx."""
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from src.common import ROOT


def user_agent():
    contact = os.environ.get("OPENLIBRARY_CONTACT", "").strip()
    env = ROOT / ".env"
    if not contact and env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("OPENLIBRARY_CONTACT="):
                contact = line.partition("=")[2].strip().strip('"').strip("'")
                break
    return "CoverDatasetCourse/1.0" + (f" ({contact})" if contact else "")


def get(url, attempts=3):
    """Только короткие запросы к официальным публичным страницам."""
    for attempt in range(attempts):
        time.sleep(1.2)
        try:
            req = Request(url, headers={"User-Agent": user_agent(), "Accept": "*/*"})
            with urlopen(req, timeout=15) as response:
                return response.read(4_000_001)
        except HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == attempts - 1:
                raise
            delay = exc.headers.get("Retry-After", "")
            wait = int(delay) if delay.isdigit() else 2 ** (attempt + 1)
            if wait > 60:
                raise RuntimeError("Источник запросил длинную паузу; остановка вместо повторов.") from exc
            print(f"HTTP {exc.code}: повтор через {wait} с.")
            time.sleep(wait)
        except URLError:
            if attempt == attempts - 1:
                raise
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError("Превышено число попыток.")


def robots_allowed(url):
    parts = urlsplit(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    try:
        body = get(robots_url).decode("utf-8", errors="replace")
    except HTTPError as exc:
        # 404 — robots.txt нет, но это не заменяет проверку ToS.
        if exc.code == 404:
            return True, "robots.txt отсутствует (404); ToS проверяются отдельно"
        return False, f"robots.txt HTTP {exc.code}; сбор остановлен"
    except (OSError, RuntimeError) as exc:
        return False, f"robots.txt недоступен: {exc}"
    if "<html" in body.lower() or "<!doctype" in body.lower():
        return False, "robots.txt вернул HTML вместо правил"
    rp = RobotFileParser(robots_url)
    rp.parse(body.splitlines())
    allowed = rp.can_fetch(user_agent(), url)
    return allowed, "robots.txt: " + ("can_fetch=True" if allowed else "can_fetch=False")


def read_cached(url, path, live=False):
    if path.exists():
        return path.read_text(encoding="utf-8"), True
    if not live:
        raise FileNotFoundError(f"Нет кеша {path.name}. Сетевой режим отключён; исходный архив не содержит этот ответ.")
    allowed, reason = robots_allowed(url)
    print(reason)
    if not allowed:
        raise RuntimeError("Правила источника не позволяют выполнить запрос.")
    data = get(url)
    if len(data) > 4_000_000:
        raise ValueError("Ответ слишком большой для демонстрации.")
    text = data.decode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text, False
