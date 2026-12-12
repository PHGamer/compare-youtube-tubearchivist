"""
TubeArchivist API integration for fetching channel data
"""

import requests
import json
from datetime import datetime
from services import DatabaseManager

class TubeArchivistSync:
    def __init__(self, base_url='http://localhost:8000', token=None, host_header=None):
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.db = DatabaseManager()
        
        if not self.token:
            raise ValueError("TubeArchivist token is required")
        
        # Use provided host header, or extract from URL if not provided
        if host_header:
            final_host_header = host_header
        else:
            from urllib.parse import urlparse
            parsed_url = urlparse(base_url)
            final_host_header = parsed_url.netloc.split(':')[0] if parsed_url.netloc else 'localhost'
        
        self.headers = {
            'Authorization': f'Token {self.token}',
            'Content-Type': 'application/json',
            'Host': final_host_header
        }
    
    def test_connection(self):
        """Test connection to TubeArchivist API"""
        endpoints_to_try = [
            "/api/ping",
            "/api/ping/", 
            "/api/channel",
            "/api/channel/",
            "/api/"
        ]
        
        for endpoint in endpoints_to_try:
            try:
                print(f"Testing endpoint: {self.base_url}{endpoint}")
                response = requests.get(
                    f"{self.base_url}{endpoint}",
                    headers=self.headers,
                    timeout=5
                )
                print(f"Response status: {response.status_code}")
                if response.status_code == 200:
                    return True
                elif response.status_code == 404:
                    continue  # Try next endpoint
                else:
                    print(f"Error response: {response.text[:200]}")
            except requests.exceptions.ConnectTimeout:
                print(f"Timeout connecting to {self.base_url}{endpoint}")
                continue
            except requests.exceptions.ConnectionError as e:
                print(f"Connection error for {endpoint}: {str(e)}")
                continue
            except Exception as e:
                print(f"Test failed for {endpoint}: {str(e)}")
                continue
        
        return False
    
    def get_all_channels(self):
        """Get all channels from TubeArchivist"""
        channels = []
        page = 1
        
        # First test connection
        if not self.test_connection():
            raise Exception("Cannot connect to TubeArchivist API - all endpoints failed")
        
        try:
            while True:
                print(f"Fetching channel page {page}...")
                response = requests.get(
                    f"{self.base_url}/api/channel/",
                    headers=self.headers,
                    params={'page': page},
                    timeout=30
                )
                
                print(f"API Response status: {response.status_code}")
                if response.status_code == 401:
                    raise Exception("Authentication failed - check your TubeArchivist token")
                elif response.status_code == 403:
                    raise Exception("Access forbidden - token may not have required permissions")
                elif response.status_code == 404:
                    raise Exception("API endpoint not found - TubeArchivist version may be incompatible")
                elif response.status_code != 200:
                    raise Exception(f"API returned error {response.status_code}: {response.text[:200]}")
                
                response.raise_for_status()
                
                data = response.json()
                page_channels = data.get('data', [])
                
                if not page_channels:
                    print(f"No more channels on page {page}")
                    break
                
                channels.extend(page_channels)
                print(f"Added {len(page_channels)} channels from page {page}")
                
                # Check pagination info to determine if there are more pages
                pagination = data.get('paginate', {})
                current_page = pagination.get('current_page', page)
                last_page = pagination.get('last_page', current_page)
                
                print(f"Current page: {current_page}, Last page: {last_page}")
                
                if current_page >= last_page:
                    print("Reached last page")
                    break
                
                page += 1
                    
        except requests.exceptions.RequestException as e:
            raise Exception(f"Error fetching TubeArchivist channels: {str(e)}")
        except Exception as e:
            raise Exception(f"Unexpected error: {str(e)}")
        
        return channels
    
    def get_channel_videos(self, channel_id):
        """Get video count for a specific channel"""
        try:
            response = requests.get(
                f"{self.base_url}/api/video/",
                headers=self.headers,
                params={'channel': channel_id},
                timeout=30
            )
            response.raise_for_status()
            
            data = response.json()
            return len(data.get('data', []))
            
        except requests.exceptions.RequestException as e:
            print(f"Error fetching videos for channel {channel_id}: {str(e)}")
            return 0
        except Exception as e:
            print(f"Unexpected error fetching videos: {str(e)}")
            return 0
    
    def get_channel_stats(self, channel_data):
        """Get accurate channel statistics by querying the video API"""
        channel_id = channel_data.get('channel_id')
        if not channel_id:
            return {'video_count': 0, 'subscriber_count': 0, 'view_count': 0}
        
        try:
            # Get actual video count from video search API
            video_count = self.get_video_count_for_channel(channel_id)
            
            return {
                'video_count': video_count,
                'subscriber_count': channel_data.get('channel_subs', 0),
                'view_count': channel_data.get('channel_views', 0)
            }
        except Exception as e:
            print(f"Error getting stats for channel {channel_id}: {e}")
            return {
                'video_count': 0,
                'subscriber_count': channel_data.get('channel_subs', 0),
                'view_count': channel_data.get('channel_views', 0)
            }
    
    def get_video_count_for_channel(self, channel_id):
        """Get accurate video count for a specific channel"""
        try:
            response = requests.get(
                f"{self.base_url}/api/video/",
                headers=self.headers,
                params={'channel': channel_id, 'page_size': 1},
                timeout=10
            )
            response.raise_for_status()
            
            data = response.json()
            return data.get('paginate', {}).get('total_hits', 0)
            
        except Exception as e:
            print(f"Error getting video count for channel {channel_id}: {e}")
            return 0
    
    def download_channel_icon(self, channel_id, icon_url):
        """Download and save channel icon locally with better error handling"""
        if not icon_url:
            return None
        
        try:
            # Create icons directory if it doesn't exist
            import os
            os.makedirs('static/icons', exist_ok=True)
            
            # Check if icon already exists
            icon_path = f'static/icons/{channel_id}.jpg'
            if os.path.exists(icon_path):
                return f'/{icon_path}'

            # Handle relative URLs from TubeArchivist
            if icon_url.startswith('/'):
                icon_url = f"{self.base_url}{icon_url}"

            # Download icon with timeout and headers
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            response = requests.get(icon_url, timeout=10, headers=headers)
            response.raise_for_status()
            
            # Verify content type is an image
            content_type = response.headers.get('content-type', '')
            if not content_type.startswith('image/'):
                # Silently skip non-image content
                return None
            
            # Save to local file
            with open(icon_path, 'wb') as f:
                f.write(response.content)
            
            return f'/{icon_path}'
            
        except requests.exceptions.RequestException as e:
            # Only log if it's not a 500 error (TubeArchivist icon cache issue)
            if '500' not in str(e):
                print(f"Network error downloading icon for {channel_id}: {str(e)}")
            return None
        except Exception as e:
            # Silently handle other errors (icon download is optional)
            return None
    
    def sync_channels(self):
        """Main sync function to update database with TubeArchivist channels"""
        try:
            # Test connection first
            if not self.test_connection():
                raise Exception("Cannot connect to TubeArchivist API")
            
            print("Fetching TubeArchivist channels...")
            channels = self.get_all_channels()
            
            if not channels:
                print("No channels found in TubeArchivist")
                return {
                    'success': True,
                    'channels_synced': 0,
                    'message': 'No channels found in TubeArchivist'
                }
            
            print(f"Found {len(channels)} channels in TubeArchivist")
            
            # Reset TubeArchivist flags in database
            self.db.reset_source_flags('tubearchivist')
            
            # Update database with TubeArchivist data
            print("Updating database...")
            synced_count = 0
            icons_downloaded = 0
            icons_failed = 0
            
            for channel in channels:
                try:
                    # Extract channel information
                    channel_id = channel.get('channel_id')
                    if not channel_id:
                        continue
                    
                    # Get channel statistics
                    stats = self.get_channel_stats(channel)
                    
                    # Prepare channel data for database
                    channel_data = {
                        'channel_id': channel_id,
                        'name': channel.get('channel_name', 'Unknown'),
                        'video_count': stats['video_count']
                    }
                    
                    # Download and save channel icon if available
                    thumb_url = channel.get('channel_thumb_url')
                    if thumb_url:
                        local_icon_path = self.download_channel_icon(channel_id, thumb_url)
                        if local_icon_path:
                            channel_data['icon_url'] = f'/{local_icon_path}'
                            icons_downloaded += 1
                        else:
                            icons_failed += 1
                    
                    # Update database
                    self.db.update_channel(channel_data, source='tubearchivist')
                    synced_count += 1
                    
                except Exception as e:
                    print(f"Error processing channel {channel.get('channel_id', 'unknown')}: {str(e)}")
                    continue

            # Summary message
            print(f"TubeArchivist sync completed! Synced {synced_count} channels")
            if icons_downloaded > 0 or icons_failed > 0:
                print(f"Icons: {icons_downloaded} downloaded, {icons_failed} failed (TubeArchivist cache issues)")

            return {
                'success': True,
                'channels_synced': synced_count,
                'message': f'Successfully synced {synced_count} TubeArchivist channels'
            }
            
        except Exception as e:
            error_msg = str(e)
            print(f"TubeArchivist sync failed: {error_msg}")
            return {
                'success': False,
                'error': error_msg
            }
    
    def get_download_queue(self):
        """Get current download queue from TubeArchivist"""
        try:
            response = requests.get(
                f"{self.base_url}/api/download/",
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            
            data = response.json()
            return data.get('data', [])
            
        except Exception as e:
            print(f"Error fetching download queue: {str(e)}")
            return []
    
    def add_channels_to_download(self, channel_urls):
        """Add multiple channels to TubeArchivist download queue"""
        try:
            for url in channel_urls:
                response = requests.post(
                    f"{self.base_url}/api/download/",
                    headers=self.headers,
                    json={'data': [{'youtube_id': url}]},
                    timeout=30
                )
                response.raise_for_status()
            
            return True
            
        except Exception as e:
            print(f"Error adding channels to download queue: {str(e)}")
            return False

def setup_tubearchivist_auth():
    """Helper function to set up TubeArchivist authentication"""
    print("Setting up TubeArchivist authentication...")
    print("1. Log in to your TubeArchivist web interface")
    print("2. Go to Settings > API")
    print("3. Create a new API token")
    print("4. Set the TUBEARCHIVIST_TOKEN environment variable")
    print("5. Optionally set TUBEARCHIVIST_URL if not using default")

if __name__ == "__main__":
    # Test the TubeArchivist sync
    import os
    
    token = os.environ.get('TUBEARCHIVIST_TOKEN')
    if not token:
        print("TUBEARCHIVIST_TOKEN environment variable not set")
        setup_tubearchivist_auth()
    else:
        sync = TubeArchivistSync(token=token)
        try:
            result = sync.sync_channels()
            print(json.dumps(result, indent=2))
        except Exception as e:
            print(f"Error: {e}")