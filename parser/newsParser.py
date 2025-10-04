import asyncio
import aiohttp
from bs4 import BeautifulSoup
from datetime import datetime
from collections import deque

# ===============================
# Настройки источников новостей
# ===============================
NEWS_SOURCES = {
    "Gazeta": "https://www.gazeta.ru/news/",
    "Lenta": "https://lenta.ru/",
    "RBC": "https://www.rbc.ru/",
    "RIA": "https://ria.ru/lenta/",
}

# Заголовок User-Agent для обхода простых блокировок
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
)

# ===============================
# Структуры для хранения уже увиденных ссылок
# ===============================
seen_set = set()  # быстрый поиск по ссылке
seen_queue = deque(maxlen=1000)  # ограниченная очередь для удаления старых ссылок


# ===============================
# Утилиты
# ===============================
def add_seen(link: str) -> bool:
    """
    Добавляет ссылку в список уже увиденных.
    Возвращает True, если ссылка новая, False если уже была.
    """
    if link not in seen_set:
        seen_set.add(link)
        seen_queue.append(link)
        if len(seen_queue) == seen_queue.maxlen:
            oldest = seen_queue.popleft()
            seen_set.remove(oldest)
        return True
    return False


def parse_time_to_timestamp(time_str: str) -> int:
    """
    Преобразует строку времени вида 'HH:MM' в timestamp с сегодняшней датой.
    Если парсинг не удался — возвращает текущий timestamp.
    """
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        dt = datetime.strptime(f"{today} {time_str}", "%Y-%m-%d %H:%M")
        return int(dt.timestamp())
    except:
        return int(datetime.now().timestamp())


# ===============================
# Асинхронные функции для запросов и парсинга
# ===============================
async def fetch(session, url: str) -> str:
    """
    Делает GET-запрос и возвращает HTML страницы.
    В случае ошибки возвращает пустую строку.
    """
    try:
        async with session.get(url, timeout=15) as response:
            return await response.text()
    except:
        return ""


# --- Парсеры для конкретных сайтов ---
async def parse_gazeta(html: str):
    soup = BeautifulSoup(html, "html.parser")
    items = soup.select("a.b_ear.m_techlisting")[:5]
    news = []
    for item in items:
        link = item.get("href")
        if link.startswith("/"):
            link = "https://www.gazeta.ru" + link
        title_tag = item.select_one("div.b_ear-title")
        title = title_tag.text.strip() if title_tag else "Без названия"
        time_tag = item.select_one("time.b_ear-time")
        ts = (
            parse_time_to_timestamp(time_tag.text.strip())
            if time_tag
            else int(datetime.now().timestamp())
        )
        news.append((ts, title, link))
    return news


async def parse_lenta(html: str):
    soup = BeautifulSoup(html, "html.parser")
    top_column = soup.select_one("div.topnews__column")
    if not top_column:
        return []
    news = []
    for card in top_column.select("a.card-mini._topnews"):
        link = card.get("href")
        if link.startswith("/"):
            link = "https://lenta.ru" + link
        title_tag = card.select_one("h3.card-mini__title")
        title = title_tag.text.strip() if title_tag else "Без названия"
        time_tag = card.select_one("time.card-mini__info-item")
        ts = (
            parse_time_to_timestamp(time_tag.text.strip())
            if time_tag
            else int(datetime.now().timestamp())
        )
        news.append((ts, title, link))
    return news


async def parse_rbc(html: str):
    soup = BeautifulSoup(html, "html.parser")
    feed = soup.select_one("div.js-news-feed-list")
    if not feed:
        return []
    items = feed.select("a.news-feed__item")[:5]
    news = []
    for item in items:
        link = item.get("href")
        title_tag = item.select_one("span.g-inline-text-badges__text")
        title = title_tag.text.strip() if title_tag else "Без названия"
        time_tag = item.select_one("span.news-feed__item__date-text")
        ts = (
            parse_time_to_timestamp(time_tag.text.strip())
            if time_tag
            else int(datetime.now().timestamp())
        )
        news.append((ts, title, link))
    return news


async def parse_ria(html: str):
    soup = BeautifulSoup(html, "html.parser")
    feed = soup.select("div.list > div.list-item")[:5]
    news = []
    for item in feed:
        link_tag = item.select_one("a.list-item__title")
        if not link_tag:
            continue
        link = link_tag.get("href")
        title = link_tag.text.strip()
        time_tag = item.select_one("div.list-item__info-item[data-type='date']")
        ts = (
            parse_time_to_timestamp(time_tag.text.strip())
            if time_tag
            else int(datetime.now().timestamp())
        )
        news.append((ts, title, link))
    return news


# ===============================
# Главная функция для импорта
# ===============================
PARSERS = {
    "Gazeta": parse_gazeta,
    "Lenta": parse_lenta,
    "RBC": parse_rbc,
    "RIA": parse_ria,
}


async def get_news():
    """
    Возвращает список свежих новостей [(timestamp, title, link), ...].
    Фильтрует уже увиденные ссылки.
    """
    results = []
    async with aiohttp.ClientSession(headers={"User-Agent": USER_AGENT}) as session:
        tasks = [fetch(session, url) for url in NEWS_SOURCES.values()]
        htmls = await asyncio.gather(*tasks)
        for i, (name, _) in enumerate(NEWS_SOURCES.items()):
            parser = PARSERS[name]
            news = await parser(htmls[i])
            for item in news:
                if add_seen(item[2]):  # проверяем по ссылке
                    results.append(item)
    return results
