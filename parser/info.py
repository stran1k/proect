import asyncio
from .newsParser import get_news


async def main():
    print()
    news = await get_news()
    print(news)
    return news


asyncio.run(main())
