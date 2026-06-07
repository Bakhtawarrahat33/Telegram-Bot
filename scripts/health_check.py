import sys; sys.path.insert(0, '.')
print('=== 1. Imports ===')
from telegram_news_bot.database.client import supabase
from telegram_news_bot.database.queries import (
    get_posting_stats, get_unposted_articles, get_active_sources,
    increment_pipeline_retries
)
from telegram_news_bot.services.cleaner import clean_article, extract_published_at
from telegram_news_bot.utils.config import MAX_PIPELINE_RETRIES, MAX_RETRY_ATTEMPTS
from bs4 import BeautifulSoup
print('  All imports OK\n')

print('=== 2. Config ===')
print(f'  MAX_PIPELINE_RETRIES: {MAX_PIPELINE_RETRIES}')
print(f'  MAX_RETRY_ATTEMPTS: {MAX_RETRY_ATTEMPTS}\n')

print('=== 3. extract_published_at ===')
html = '<meta property="article:published_time" content="2026-06-03T12:17:00+00:00">'
soup = BeautifulSoup(html, 'lxml')
dt = extract_published_at(soup)
print(f'  article:published_time -> {dt}')
assert dt == '2026-06-03T12:17:00+00:00'

html2 = '<time datetime="2026-06-03T10:30:00Z">Jun 3</time>'
soup2 = BeautifulSoup(html2, 'lxml')
dt2 = extract_published_at(soup2)
print(f'  time[datetime] -> {dt2}')
assert dt2 is not None
print('  extract_published_at OK\n')

print('=== 4. Supabase connection ===')
r = supabase.table('sources').select('id').limit(1).execute()
print(f'  Sources query OK, data: {r.data is not None}')
assert r.data is not None

print('=== 5. Active sources ===')
sources = get_active_sources()
print(f'  Found {len(sources)} active sources')
for s in sources:
    print(f'    - {s["name"]}')

print('=== 6. Unposted articles (pipeline_retries filter) ===')
unposted = get_unposted_articles()
print(f'  Found {len(unposted)} articles ready for dispatch')
for a in unposted[:5]:
    retries = a.get('pipeline_retries') or 0
    print(f'    ID {a["id"]}: status={a["status"]}, retries={retries}/{MAX_PIPELINE_RETRIES}')

print('=== 7. Posting stats ===')
stats = get_posting_stats()
print(f'  Total: {stats["total_articles"]}, Posted today: {stats["posted_today"]}, Failed today: {stats["failed_today"]}, Sources: {stats["active_sources"]}')

print('=== 8. increment_pipeline_retries (fake ID — should not crash) ===')
result = increment_pipeline_retries(99999)
print(f'  Called on non-existent article: {result}')

print('=== 9. clean_article preserves published_at ===')
article = {'title': 'Test', 'content': '<p>hello</p>', 'published_at': '2026-06-03T12:00:00'}
cleaned = clean_article(article)
print(f'  published_at preserved: {cleaned.get("published_at")}')
assert cleaned.get('published_at') == '2026-06-03T12:00:00'

print('\n--- ALL CHECKS PASSED ---')
