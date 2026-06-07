import sys; sys.path.insert(0, '.')
from telegram_news_bot.database.queries import get_unposted_articles, get_posting_stats

stats = get_posting_stats()
print('Stats:', stats)

arts = get_unposted_articles()
print(f'Unposted articles: {len(arts)}')
for a in arts:
    print(f'  ID {a["id"]}: status={a["status"]}, retries={a.get("pipeline_retries",0)}')
