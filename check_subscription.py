"""
Check if a specific channel exists and if you're subscribed to it
"""
import sys
from youtube_sync import YouTubeSync

def check_subscription_status(channel_id):
    """Check if user is subscribed to a specific channel"""
    
    yt_sync = YouTubeSync()
    
    if not yt_sync.authenticate():
        print("❌ Failed to authenticate with YouTube")
        return
    
    try:
        # First, check if the channel exists at all
        print(f"🔍 Checking channel: {channel_id}\n")
        
        request = yt_sync.service.channels().list(
            part='snippet,statistics',
            id=channel_id
        )
        response = request.execute()
        
        if not response.get('items'):
            print("❌ Channel does not exist or is private/deleted")
            return
        
        channel = response['items'][0]
        snippet = channel['snippet']
        stats = channel['statistics']
        
        print(f"✅ Channel EXISTS and is accessible:")
        print(f"   Name: {snippet['title']}")
        print(f"   Videos: {stats.get('videoCount', 'Unknown')}")
        print(f"   Subscribers: {stats.get('subscriberCount', 'Hidden')}")
        print(f"   Description: {snippet['description'][:100]}...")
        
        # Now check if we're subscribed to it
        print(f"\n🔍 Checking subscription status...\n")
        
        try:
            sub_request = yt_sync.service.subscriptions().list(
                part='snippet',
                mine=True,
                forChannelId=channel_id,
                maxResults=1
            )
            sub_response = sub_request.execute()
            
            if sub_response.get('items'):
                print("✅ YOU ARE SUBSCRIBED to this channel!")
                print("   The channel should show up in sync, but YouTube API pagination might be missing it.")
                return True
            else:
                print("❌ You are NOT subscribed to this channel")
                return False
                
        except Exception as e:
            print(f"⚠️  Could not check subscription status: {e}")
            print("   This might be a shared/brand account issue")
            return None
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == '__main__':
    if len(sys.argv) < 2:
        # Default to the Eatyourkimchi Studio channel
        channel_id = "UCLMtDePlMyiqv2XC_ByNEVQ"
        print("Using default: Eatyourkimchi Studio\n")
    else:
        channel_id = sys.argv[1]
    
    result = check_subscription_status(channel_id)
    
    if result:
        print("\n💡 Solution: Use the add_channel_manual.py script to add this channel to your database")
        print(f"   docker exec compare-yt-ta python add_channel_manual.py {channel_id}")
