"""
Search the local channel database by one or more channel-name terms.
"""
import argparse
import sqlite3


def search_channels(terms, database="data/channels.db"):
    """Search channel names for any of the supplied case-insensitive terms."""
    conn = sqlite3.connect(database)
    conn.row_factory = sqlite3.Row

    clauses = " OR ".join("LOWER(name) LIKE LOWER(?)" for _ in terms)
    parameters = tuple(f"%{term}%" for term in terms)

    results = conn.execute(f"""
        SELECT channel_id, name, is_in_youtube, is_in_tubearchivist, youtube_video_count
        FROM channels
        WHERE {clauses}
        ORDER BY is_in_youtube DESC, is_in_tubearchivist DESC, name
    """, parameters).fetchall()

    conn.close()
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Search channels in the local comparison database by name."
    )
    parser.add_argument("terms", nargs="+", help="One or more name fragments to search for")
    parser.add_argument("--database", default="data/channels.db", help="SQLite database path")
    args = parser.parse_args()

    results = search_channels(args.terms, args.database)

    print(f"\n🔍 Channels matching: {', '.join(args.terms)}\n")

    if not results:
        print("❌ No channels found")
        return 0

    for row in results:
        print(f"📺 {row['name']}")
        print(f"   ID: {row['channel_id']}")
        print(f"   YouTube: {'✅ Yes' if row['is_in_youtube'] else '❌ No'}")
        print(f"   TubeArchivist: {'✅ Yes' if row['is_in_tubearchivist'] else '❌ No'}")
        print(f"   Videos: {row['youtube_video_count'] or 0}")
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
