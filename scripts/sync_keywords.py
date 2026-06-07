"""
Sync keywords from scripts/keywords.json into Supabase.
Idempotent — safe to run anytime, only inserts missing keywords.
Never deletes keywords from the DB.

Usage:
    python scripts/sync_keywords.py
    python scripts/sync_keywords.py --dry-run    # preview only, no changes
"""

import argparse
import json
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from telegram_news_bot.database.client import supabase
from telegram_news_bot.utils.logger import get_logger

log = get_logger(__name__)

KEYWORDS_FILE = Path(__file__).resolve().parent / "keywords.json"


def load_keywords() -> dict[str, list[str]]:
    with open(KEYWORDS_FILE, encoding="utf-8") as f:
        return json.load(f)


def get_category_id_map() -> dict[str, int]:
    result = supabase.table("categories").select("id, name").execute()
    return {row["name"]: row["id"] for row in (result.data or [])}


def get_existing_keywords() -> set[tuple[int, str]]:
    """Return {(category_id, word), ...} for all keywords currently in DB."""
    result = supabase.table("keywords").select("word, category_id").execute()
    if not result or not result.data:
        return set()
    return {(row["category_id"], row["word"]) for row in result.data}


def sync(dry_run: bool = False) -> dict:
    keywords = load_keywords()
    cat_map = get_category_id_map()
    existing = get_existing_keywords()

    stats: dict[str, int] = {"total_in_json": 0, "already_in_db": 0, "new": 0, "skipped_no_category": 0}

    for category_name, words in keywords.items():
        cat_id = cat_map.get(category_name)
        if cat_id is None:
            log.warning(f"Category '{category_name}' not found in DB — skipping")
            stats["skipped_no_category"] += 1
            continue

        for word in words:
            stats["total_in_json"] += 1
            if (cat_id, word) in existing:
                stats["already_in_db"] += 1
                continue

            stats["new"] += 1
            log.info(f"  + {word} -> {category_name}")

            if not dry_run:
                supabase.table("keywords").insert(
                    {"word": word, "category_id": cat_id}
                ).execute()

    return stats


def main():
    parser = argparse.ArgumentParser(description="Sync keywords from JSON to Supabase")
    parser.add_argument("--dry-run", action="store_true", help="Preview only, no DB changes")
    args = parser.parse_args()

    if args.dry_run:
        print("[DRY RUN] No changes will be made\n")
    else:
        print("Syncing keywords to Supabase...\n")

    if not KEYWORDS_FILE.exists():
        print(f"Error: keywords.json not found at {KEYWORDS_FILE}")
        sys.exit(1)

    try:
        stats = sync(dry_run=args.dry_run)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

    print()
    print("=" * 40)
    print(f"  Total in JSON:     {stats['total_in_json']}")
    print(f"  Already in DB:     {stats['already_in_db']}")
    print(f"  Newly added:       {stats['new']}")
    print(f"  Skipped (no cat):  {stats['skipped_no_category']}")
    print("=" * 40)

    if args.dry_run and stats["new"] > 0:
        print(f"\n  Run without --dry-run to add {stats['new']} missing keyword(s)")

    print("Done")


if __name__ == "__main__":
    main()
