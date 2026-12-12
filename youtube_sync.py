"""
YouTube API integration for fetching subscription data
"""

import os
import json
import sqlite3
from datetime import datetime, timedelta
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from services import DatabaseManager

# YouTube API scopes
SCOPES = ['https://www.googleapis.com/auth/youtube.readonly']

class YouTubeSync:
    def __init__(self, credentials_path='credentials.json', db_path='data/channels.db'):
        self.credentials_path = credentials_path
        self.db_path = db_path
        self.service = None
        self.db = DatabaseManager()
    
    def get_db_connection(self):
        """Get database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def get_stored_token(self):
        """Get stored token from database"""
        try:
            conn = self.get_db_connection()
            token_row = conn.execute(
                "SELECT access_token, refresh_token, token_expiry FROM tokens WHERE service = 'youtube'"
            ).fetchone()
            conn.close()
            
            if token_row:
                # Convert to Credentials object
                expiry = datetime.fromisoformat(token_row['token_expiry']) if token_row['token_expiry'] else None
                creds = Credentials(
                    token=token_row['access_token'],
                    refresh_token=token_row['refresh_token'],
                    token_uri='https://oauth2.googleapis.com/token',
                    client_id=self._get_client_id(),
                    client_secret=self._get_client_secret(),
                    expiry=expiry
                )
                return creds
        except Exception as e:
            print(f"Error getting stored token: {e}")
        return None
    
    def store_token(self, creds):
        """Store token in database"""
        try:
            conn = self.get_db_connection()
            expiry_str = creds.expiry.isoformat() if creds.expiry else None
            
            # Upsert token
            conn.execute("""
                INSERT OR REPLACE INTO tokens (service, access_token, refresh_token, token_expiry, updated_at)
                VALUES ('youtube', ?, ?, ?, CURRENT_TIMESTAMP)
            """, (creds.token, creds.refresh_token, expiry_str))
            conn.commit()
            conn.close()
            print("Token stored successfully")
        except Exception as e:
            print(f"Error storing token: {e}")
    
    def _get_client_id(self):
        """Get client ID from credentials file"""
        with open(self.credentials_path, 'r') as f:
            creds_data = json.load(f)
            return creds_data['installed']['client_id']
    
    def _get_client_secret(self):
        """Get client secret from credentials file"""
        with open(self.credentials_path, 'r') as f:
            creds_data = json.load(f)
            return creds_data['installed']['client_secret']
    
    def is_authenticated(self):
        """Check if we have valid authentication"""
        creds = self.get_stored_token()
        if creds:
            if creds.valid:
                return True
            elif creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                    self.store_token(creds)
                    return True
                except Exception as e:
                    print(f"Token refresh failed: {e}")
                    return False
        return False
    
    def get_auth_url(self):
        """Get OAuth authorization URL"""
        if not os.path.exists(self.credentials_path):
            raise Exception('Credentials file not found')
            
        flow = InstalledAppFlow.from_client_secrets_file(
            self.credentials_path, SCOPES)
        flow.redirect_uri = 'urn:ietf:wg:oauth:2.0:oob'
        
        auth_url, _ = flow.authorization_url(prompt='consent')
        return auth_url
    
    def authenticate_with_code(self, auth_code):
        """Authenticate using authorization code"""
        try:
            if not os.path.exists(self.credentials_path):
                raise Exception('Credentials file not found')
                
            flow = InstalledAppFlow.from_client_secrets_file(
                self.credentials_path, SCOPES)
            flow.redirect_uri = 'urn:ietf:wg:oauth:2.0:oob'
            
            # Exchange code for token
            flow.fetch_token(code=auth_code)
            creds = flow.credentials
            
            # Store credentials in database
            self.store_token(creds)
            return True
            
        except Exception as e:
            print(f"Authentication failed: {str(e)}")
            return False
    
    def authenticate(self):
        """Authenticate with YouTube API using OAuth2 with database token storage"""
        creds = self.get_stored_token()
        
        # Check if we have valid credentials
        if creds and creds.valid:
            self.service = build('youtube', 'v3', credentials=creds)
            return True
        
        # Try to refresh if expired
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                self.store_token(creds)
                self.service = build('youtube', 'v3', credentials=creds)
                return True
            except Exception as e:
                print(f"Token refresh failed: {e}")
        
        # No valid credentials, need new authorization
        print("No valid YouTube credentials found. Please use the web interface to authenticate.")
        return False
    
    def get_my_subscriptions(self):
        """Get all channels the authenticated user is subscribed to"""
        if not self.service:
            raise Exception("Not authenticated. Call authenticate() first.")
        
        subscriptions = []
        next_page_token = None
        page_count = 0
        
        try:
            while True:
                page_count += 1
                request = self.service.subscriptions().list(
                    part='snippet',
                    mine=True,
                    maxResults=50,
                    pageToken=next_page_token
                )
                
                response = request.execute()
                items = response.get('items', [])

                print(f"Fetching subscriptions page {page_count}: {len(items)} items")

                for item in items:
                    snippet = item['snippet']
                    channel_data = {
                        'channel_id': snippet['resourceId']['channelId'],
                        'name': snippet['title'],
                        'description': snippet['description'],
                        'icon_url': snippet['thumbnails']['default']['url'],
                        'published_at': snippet['publishedAt']
                    }
                    subscriptions.append(channel_data)

                # Check pagination info
                page_info = response.get('pageInfo', {})
                total_results = page_info.get('totalResults', 'unknown')
                print(f"YouTube API reports total subscriptions: {total_results}")
                print(f"Collected so far: {len(subscriptions)}")

                next_page_token = response.get('nextPageToken')
                if not next_page_token:
                    print(f"No more pages. Final count: {len(subscriptions)}")
                    break

        except Exception as e:
            raise Exception(f"Error fetching subscriptions: {str(e)}")

        return subscriptions
    
    def get_channel_stats(self, channel_ids):
        """Get statistics for multiple channels"""
        if not self.service:
            raise Exception("Not authenticated. Call authenticate() first.")
        
        stats = {}
        
        # YouTube API allows up to 50 channel IDs per request
        for i in range(0, len(channel_ids), 50):
            batch_ids = channel_ids[i:i+50]
            
            try:
                request = self.service.channels().list(
                    part='statistics',
                    id=','.join(batch_ids)
                )
                
                response = request.execute()
                
                for item in response.get('items', []):
                    channel_id = item['id']
                    statistics = item['statistics']
                    stats[channel_id] = {
                        'video_count': int(statistics.get('videoCount', 0)),
                        'subscriber_count': int(statistics.get('subscriberCount', 0)),
                        'view_count': int(statistics.get('viewCount', 0))
                    }
                    
            except Exception as e:
                print(f"Error fetching stats for batch: {str(e)}")
        
        return stats
    
    def sync_subscriptions(self):
        """Main sync function to update database with YouTube subscriptions"""
        try:
            # Authenticate if needed
            if not self.service:
                self.authenticate()
            
            print("Fetching YouTube subscriptions...")
            subscriptions = self.get_my_subscriptions()
            
            if not subscriptions:
                raise Exception("No subscriptions found")
            
            print(f"Found {len(subscriptions)} subscriptions")
            
            # Get channel statistics
            channel_ids = [sub['channel_id'] for sub in subscriptions]
            print("Fetching channel statistics...")
            stats = self.get_channel_stats(channel_ids)
            
            # Get list of channels currently marked as YouTube subscriptions
            conn = self.db.get_connection()
            current_youtube_channels = conn.execute(
                "SELECT channel_id, last_updated FROM channels WHERE is_in_youtube = 1"
            ).fetchall()
            current_youtube_ids = {row[0] for row in current_youtube_channels}
            conn.close()
            
            # Get IDs from API results
            api_youtube_ids = {sub['channel_id'] for sub in subscriptions}
            
            # Find channels that were previously marked but not found in API
            potentially_unsubscribed = current_youtube_ids - api_youtube_ids
            
            # Identify channels to preserve (recently active)
            # Note: YouTube API often doesn't return all subscriptions (988 vs actual count)
            # We preserve channels for 180 days to avoid losing subscriptions due to API limitations
            channels_to_preserve = set()
            if potentially_unsubscribed:
                print(f"Warning: {len(potentially_unsubscribed)} channels not found in API results.")
                print(f"Note: YouTube API has known limitations and may not return all subscriptions")
                conn = self.db.get_connection()
                recent_threshold = "datetime('now', '-180 days')"
                
                for channel_id in potentially_unsubscribed:
                    # Check if channel was recently updated or exists in TubeArchivist
                    result = conn.execute(
                        f"SELECT name, is_in_tubearchivist FROM channels WHERE channel_id = ? AND (last_updated > {recent_threshold} OR is_in_tubearchivist = 1)",
                        (channel_id,)
                    ).fetchone()
                    
                    if result:
                        channels_to_preserve.add(channel_id)
                        print(f"Preserving channel: {result[0]} ({channel_id})")
                
                conn.close()
                print(f"Preserving {len(channels_to_preserve)} channels from API inconsistencies")
            
            # Only reset YouTube flags for channels that are NOT being preserved
            conn = self.db.get_connection()
            try:
                if channels_to_preserve:
                    # Reset only non-preserved channels
                    placeholders = ','.join('?' * len(channels_to_preserve))
                    conn.execute(
                        f"UPDATE channels SET is_in_youtube = 0 WHERE is_in_youtube = 1 AND channel_id NOT IN ({placeholders})",
                        list(channels_to_preserve)
                    )
                else:
                    # Reset all if nothing to preserve
                    conn.execute("UPDATE channels SET is_in_youtube = 0")
                conn.commit()
            finally:
                conn.close()
            
            # Update database with subscription data from API
            print("Updating database...")
            for subscription in subscriptions:
                channel_id = subscription['channel_id']
                channel_stats = stats.get(channel_id, {})
                
                channel_data = {
                    'channel_id': channel_id,
                    'name': subscription['name'],
                    'icon_url': subscription['icon_url'],
                    'video_count': channel_stats.get('video_count', 0)
                }
                
                self.db.update_channel(channel_data, source='youtube')
            
            print("YouTube sync completed successfully!")
            return {
                'success': True,
                'channels_synced': len(subscriptions),
                'message': f'Successfully synced {len(subscriptions)} YouTube subscriptions'
            }
            
        except Exception as e:
            error_msg = str(e)
            print(f"YouTube sync failed: {error_msg}")
            return {
                'success': False,
                'error': error_msg
            }

def setup_youtube_auth():
    """Helper function to set up YouTube authentication"""
    print("Setting up YouTube authentication...")
    print("1. Go to Google Cloud Console: https://console.cloud.google.com/")
    print("2. Create a new project or select an existing one")
    print("3. Enable the YouTube Data API v3")
    print("4. Create credentials (OAuth 2.0 Client ID)")
    print("5. Download the credentials file as 'credentials.json'")
    print("6. Place it in the project root directory")
    
if __name__ == "__main__":
    # Test the YouTube sync
    sync = YouTubeSync()
    try:
        result = sync.sync_subscriptions()
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"Error: {e}")
        setup_youtube_auth()