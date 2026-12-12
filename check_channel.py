"""
Quick script to check if a channel exists in the database
"""
import sqlite3
import sys

def check_channel(search_term):
    conn = sqlite3.connect('data/channels.db')
    conn.row_factory = sqlite3.Row
    
    # Search by name (case insensitive)
    print(f"\n🔍 Searching for channels matching: '{search_term}'\n")
    
    results = conn.execute("""
        SELECT channel_id, name, 
               is_in_youtube, is_in_tubearchivist,
               youtube_video_count, tubearchivist_video_count,
               last_updated
        FROM channels 
        WHERE LOWER(name) LIKE LOWER(?)
        ORDER BY name
    """, (f'%{search_term}%',)).fetchall()
    
    if not results:
        print("❌ No channels found matching that name.")
        print("\nTips:")
        print("  1. Make sure you've run 'Sync YouTube' recently")
        print("  2. Verify you're subscribed to this channel on YouTube.com")
        print("  3. Try searching with a different keyword")
    else:
        print(f"✅ Found {len(results)} matching channel(s):\n")
        for row in results:
            print(f"📺 {row['name']}")
            print(f"   ID: {row['channel_id']}")
            print(f"   In YouTube: {'✅ Yes' if row['is_in_youtube'] else '❌ No'}")
            print(f"   In TubeArchivist: {'✅ Yes' if row['is_in_tubearchivist'] else '❌ No'}")
            print(f"   YouTube Videos: {row['youtube_video_count'] or 0}")
            print(f"   TubeArchivist Videos: {row['tubearchivist_video_count'] or 0}")
            print(f"   Last Updated: {row['last_updated']}")
            print()
    
    # Check total stats
    stats = conn.execute("""
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN is_in_youtube = 1 THEN 1 ELSE 0 END) as youtube_count,
            SUM(CASE WHEN is_in_tubearchivist = 1 THEN 1 ELSE 0 END) as ta_count
        FROM channels
    """).fetchone()
    
    print(f"\n📊 Database Stats:")
    print(f"   Total Channels: {stats['total']}")
    print(f"   YouTube Subscriptions: {stats['youtube_count']}")
    print(f"   TubeArchivist Channels: {stats['ta_count']}")
    
    conn.close()

if __name__ == '__main__':
    search = sys.argv[1] if len(sys.argv) > 1 else 'kimchi'
    check_channel(search)
