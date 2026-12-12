"""
Resolve a YouTube handle to a channel ID and check the local database.
"""
import argparse
import re
import sqlite3

import requests


def normalize_handle(handle):
    """Return a YouTube handle with a leading @."""
    handle = handle.strip()
    if "youtube.com/@" in handle:
        handle = "@" + handle.rstrip("/").rsplit("@", 1)[1]
    elif handle.startswith("http"):
        return None
    elif not handle.startswith("@"):
        handle = "@" + handle
    return handle


def get_channel_id_from_handle(handle):
    """Extract a YouTube channel ID from a handle page."""
    url = f"https://www.youtube.com/{handle}"

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        patterns = (
            r'"channelId":"(UC[a-zA-Z0-9_-]{22})"',
            r'"externalId":"(UC[a-zA-Z0-9_-]{22})"',
            r'/channel/(UC[a-zA-Z0-9_-]{22})',
        )

        for pattern in patterns:
            match = re.search(pattern, response.text)
            if match:
                return match.group(1)

        return None

    except Exception as exc:
        print(f"Error: {exc}")
        return None


def check_database(channel_id, database="data/channels.db"):
    """Check whether a channel ID is in the local comparison database."""
    conn = sqlite3.connect(database)
    conn.row_factory = sqlite3.Row

    result = conn.execute("""
        SELECT name, is_in_youtube, is_in_tubearchivist, last_updated
        FROM channels
        WHERE channel_id = ?
    """, (channel_id,)).fetchone()

    conn.close()
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Resolve a YouTube handle and check the local channel database."
    )
    parser.add_argument("handle", help="YouTube handle, for example @eatyourkimchi")
    parser.add_argument("--database", default="data/channels.db", help="SQLite database path")
    args = parser.parse_args()

    handle = normalize_handle(args.handle)
    if not handle:
        parser.error("Please provide a YouTube handle or a URL containing @handle")

    print(f"🔍 Checking YouTube handle: {handle}\n")

    channel_id = get_channel_id_from_handle(handle)
    if not channel_id:
        print(f"❌ Could not find channel ID for {handle}")
        print("   The handle might be invalid or the page structure changed")
        return 1

    print(f"✅ Found Channel ID: {channel_id}")
    print(f"📺 Channel URL: https://www.youtube.com/channel/{channel_id}")

    result = check_database(channel_id, args.database)
    if result:
        print("\n✅ This channel IS in your database:")
        print(f"   Name: {result['name']}")
        print(f"   In YouTube: {'✅ Yes' if result['is_in_youtube'] else '❌ No'}")
        print(f"   In TubeArchivist: {'✅ Yes' if result['is_in_tubearchivist'] else '❌ No'}")
        print(f"   Last Updated: {result['last_updated']}")
    else:
        print("\n❌ This channel ID is NOT in your database")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
