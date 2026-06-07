import requests
import asyncio
import time
from telegram import Bot
from telegram.constants import ParseMode
from telegram.request import HTTPXRequest
from ..utils.config import TELEGRAM_BOT_TOKEN, TELEGRAM_PROXY, MAX_RETRY_ATTEMPTS
from ..database.queries import (
    get_unposted_articles,
    get_active_channels,
    update_article_status,
    log_post_attempt,
    has_been_posted_to_channel,
    increment_pipeline_retries
)
from ..services.rephraser import rephrase
from ..utils.logger import get_logger

log = get_logger(__name__)

def escape_markdown(text: str) -> str:
    """Escape Telegram MarkdownV2 special characters."""
    escape_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    for char in escape_chars:
        text = text.replace(char, f'\\{char}')
    return text


def escape_url_for_link(text: str) -> str:
    """Escape only chars needed inside MarkdownV2 [text](url): \\ ( )"""
    text = text.replace('\\', '\\\\')
    text = text.replace(')', '\\)')
    text = text.replace('(', '\\(')
    return text


def format_message(article: dict) -> str:
    title = escape_markdown(str(article.get('title', '')))
    content = escape_markdown(str(article.get('rephrased_content') or article.get('content', '')[:280]))
    url = str(article.get('url', ''))
    category = escape_markdown(str(article.get('category_name', 'General')))
    source = escape_markdown(str(article.get('source_name', 'News')))
    escaped_url = escape_url_for_link(url)

    return (
        f"📰 {title}\n\n"
        f"{content}\n\n"
        f"🏷 {category} · 📡 {source}\n"
        f"🔗 [Read more]({escaped_url})"
    )


def get_target_channels(article: dict, all_channels: list) -> list:
    """
    Route article to the channel matching its category_id.

    Rules:
    - Match article's category_id to a channel's category_id
    - If no match, fallback to Uncategorized channel (category_id=6)
    - If Uncategorized channel not found, return empty
    """
    article_category_id = article.get('category_id')
    article_id = article.get('id')
    source_name = str(article.get('source_name', '')).lower().strip()

    for ch in all_channels:
        if ch.get('category_id') == article_category_id:
            log.info(f"Article '{source_name}' (category_id={article_category_id}) -> '{ch['name']}'")
            return [ch]

    # Fallback to Uncategorized
    for ch in all_channels:
        if ch.get('category_id') == 6:
            log.warning(f"No category match (category_id={article_category_id}), falling back to '{ch['name']}'")
            return [ch]

    log.error(f"No channel found for article {article_id} (category_id={article_category_id})")
    return []


def is_test_article(article: dict) -> bool:
    """Filter out test/fake/invalid articles."""
    title = str(article.get('title', '')).lower()
    url = str(article.get('url', '')).lower()
    test_indicators = [
        'test article', 'test post', 'example.com',
        'localhost', '127.0.0.1', 'test-article',
        'sample article', 'dummy', '/archive'
    ]
    return any(i in title or i in url for i in test_indicators)


def _make_bot() -> Bot:
    if TELEGRAM_PROXY:
        request = HTTPXRequest(proxy=TELEGRAM_PROXY, read_timeout=60, write_timeout=60, connect_timeout=60)
        return Bot(token=TELEGRAM_BOT_TOKEN, request=request)
    return Bot(token=TELEGRAM_BOT_TOKEN)


async def _send_telegram(message: str, chat_id: str) -> str | None:
    """Send a message via Telegram Bot asynchronously, with fallback to HTTP request on error."""
    try:
        bot = _make_bot()
        async with bot:
            await bot.send_message(
                chat_id=chat_id,
                text=message,
                parse_mode=ParseMode.MARKDOWN_V2,
                read_timeout=60,
                write_timeout=60,
                connect_timeout=60,
            )
        return None
    except Exception as e:
        err = str(e)
        log.error(f"Telegram async send failed to {chat_id}: {err}")
        # Fallback to synchronous HTTP request
        try:
            proxies = {"https": TELEGRAM_PROXY} if TELEGRAM_PROXY else None
            url = f'https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage'
            resp = requests.post(url, data={'chat_id': chat_id, 'text': message, 'parse_mode': 'MarkdownV2'}, proxies=proxies, timeout=30)
            if resp.status_code == 200:
                result = resp.json()
                if result.get('ok'):
                    return None
                fallback_err = result.get('description', 'Unknown error')
                log.error(f"Telegram fallback error: {fallback_err}")
                return fallback_err
            else:
                fallback_err = f'HTTP {resp.status_code}: {resp.text}'
                log.error(f"Telegram fallback HTTP error: {fallback_err}")
                return fallback_err
        except Exception as fe:
            fallback_err = str(fe)
            log.error(f"Telegram fallback exception: {fallback_err}")
            return fallback_err


def post_to_telegram(message: str, chat_id: str) -> str | None:
    """Returns None on success, error string on failure.
    Attempts to send via telegram Bot, falls back to HTTP request on failure."""
    try:
        return asyncio.run(_send_telegram(message, chat_id))
    except Exception as e:
        err = str(e)
        log.error(f"post_to_telegram primary method failed: {err}")
        # Fallback using simple HTTP request
        try:
            proxy = TELEGRAM_PROXY if not TELEGRAM_PROXY else None
            proxies = {"https": TELEGRAM_PROXY} if TELEGRAM_PROXY else None
            url = f'https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage'
            resp = requests.post(url, data={'chat_id': chat_id, 'text': message, 'parse_mode': 'MarkdownV2'}, proxies=proxies, timeout=30)
            if resp.status_code == 200:
                result = resp.json()
                if result.get('ok'):
                    return None
                else:
                    fallback_err = result.get('description', 'Unknown error')
                    log.error(f"post_to_telegram fallback error: {fallback_err}")
                    return fallback_err
            else:
                fallback_err = f'HTTP {resp.status_code}: {resp.text}'
                log.error(f"post_to_telegram fallback HTTP error: {fallback_err}")
                return fallback_err
        except Exception as fe:
            fallback_err = str(fe)
            log.error(f"post_to_telegram fallback exception: {fallback_err}")
            return fallback_err


def dispatch_all() -> dict:
    """
    Main dispatch function.
    Routes each article to the channel matching its category_id.
    Falls back to Uncategorized channel if no match.
    No duplicates. Skips test articles.
    """
    attempted = success = failed = skipped = 0

    articles = get_unposted_articles()
    channels = get_active_channels()

    if not channels:
        log.warning("No active channels found - aborting dispatch.")
        return {"attempted": 0, "success": 0, "failed": 0, "skipped": 0}

    if not articles:
        log.info("No unposted articles found.")
        return {"attempted": 0, "success": 0, "failed": 0, "skipped": 0}

    log.info(f"Dispatching {len(articles)} articles to {len(channels)} active channels")

    for article in articles:
        article_id = article['id']

        # Skip test articles
        if is_test_article(article):
            log.info(f"Skipping test article: {article.get('title', '')[:50]}")
            update_article_status(article_id, 'posted')
            skipped += 1
            continue

        # Skip articles with no real content
        if not article.get('content') or len(str(article.get('content', ''))) < 50:
            log.info(f"Skipping empty article {article_id}")
            update_article_status(article_id, 'failed')
            skipped += 1
            continue

        attempted += 1

        try:
            # Rephrase
            rephrased = rephrase(
                article.get('title', ''),
                article.get('content', '')
            )
            update_article_status(article_id, 'classified', rephrased)

            # Format
            message = format_message({**article, 'rephrased_content': rephrased})

            # Route to correct channel based on source
            target_channels = get_target_channels(article, channels)

            if not target_channels:
                log.warning(f"No target channel for article {article_id}")
                update_article_status(article_id, 'failed')
                failed += 1
                continue

            article_success = True

            for channel in target_channels:
                chat_id = channel['telegram_chat_id']
                channel_id = channel['id']

                # Deduplication check
                if has_been_posted_to_channel(article_id, channel_id):
                    log.info(f"Already posted article {article_id} to {channel['name']} - skip")
                    continue

                post_success = False
                last_error = None

                for attempt in range(MAX_RETRY_ATTEMPTS):
                    err = post_to_telegram(message, chat_id)
                    if err is None:
                        post_success = True
                        log.info(f"Posted article {article_id} -> '{channel['name']}'")
                        break
                    last_error = err
                    log.warning(f"Retry {attempt + 1}/{MAX_RETRY_ATTEMPTS} for article {article_id}: {err[:80]}")
                    time.sleep(2 ** attempt)

                log_post_attempt(
                    article_id,
                    chat_id,
                    'success' if post_success else 'failed',
                    last_error,
                    attempt + 1
                )

                if not post_success:
                    article_success = False

            final_status = 'posted' if article_success else 'failed'
            update_article_status(article_id, final_status)
            if not article_success:
                increment_pipeline_retries(article_id)

            if article_success:
                success += 1
            else:
                failed += 1

        except Exception as e:
            log.error(f"Dispatch error for article {article_id}: {e}")
            update_article_status(article_id, 'failed')
            failed += 1

    log.info(
        f"Dispatch complete: {attempted} attempted, "
        f"{success} success, {failed} failed, {skipped} skipped"
    )
    return {"attempted": attempted, "success": success, "failed": failed, "skipped": skipped}
