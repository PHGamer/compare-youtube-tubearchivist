"""
Manually add a channel to the database as a YouTube subscription
"""
import sqlite3
import sys
from datetime import datetime

def add_channel_manually(channel_id):
    """Add a channel manually to YouTube subscriptions"""
    
    # First, try to get channel info from YouTube API
    try:
        from youtube_sync import YouTubeSync
        yt_sync = YouTubeSync()
        
        if not yt_sync.authenticate():
            print("❌ Failed to authenticate with YouTube")
            return False
        
        # Get channel details
        stats = yt_sync.get_channel_stats([channel_id])
        
        if channel_id not in stats:
            print(f"❌ Channel {channel_id} not found or inaccessible")
            return False
        
        # Get channel snippet info
        request = yt_sync.service.channels().list(
            part='snippet',
            id=channel_id
        )
        response = request.execute()
        
        if not response.get('items'):
            print(f"❌ Could not get channel details for {channel_id}")
            return False
        
        snippet = response['items'][0]['snippet']
        channel_stats = stats[channel_id]
        
        # Update database
        conn = sqlite3.connect('data/channels.db')
        
        # Insert or update channel
        conn.execute("""
            INSERT INTO channels 
            (channel_id, name, youtube_video_count, is_in_youtube, last_updated)
            VALUES (?, ?, ?, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(channel_id) DO UPDATE SET
                name = excluded.name,
                youtube_video_count = excluded.youtube_video_count,
                is_in_youtube = 1,
                last_updated = CURRENT_TIMESTAMP
        """, (
            channel_id,
            snippet['title'],
            channel_stats['video_count']
        ))
        
        conn.commit()
        conn.close()
        
        print(f"✅ Successfully added channel:")
        print(f"   ID: {channel_id}")
        print(f"   Name: {snippet['title']}")
        print(f"   Videos: {channel_stats['video_count']}")
        print(f"   Marked as: YouTube subscription")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python add_channel_manual.py <channel_id>")
        print("Example: python add_channel_manual.py UCS8XJpFXbmPflCJ0uG40d9Q")
        sys.exit(1)
    
    channel_id = sys.argv[1]
    add_channel_manually(channel_id)
