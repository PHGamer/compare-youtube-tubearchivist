import sqlite3
import requests
import os
from datetime import datetime
from googleapiclient.discovery import build
import json

class YouTubeService:
    def __init__(self, api_key):
        self.youtube = build('youtube', 'v3', developerKey=api_key)
    
    def get_channel_info(self, channel_id):
        """Get channel information including video count"""
        try:
            response = self.youtube.channels().list(
                part='snippet,statistics',
                id=channel_id
            ).execute()
            
            if response['items']:
                channel = response['items'][0]
                return {
                    'id': channel['id'],
                    'title': channel['snippet']['title'],
                    'description': channel['snippet']['description'],
                    'thumbnail_url': channel['snippet']['thumbnails']['default']['url'],
                    'video_count': int(channel['statistics']['videoCount'])
                }
        except Exception as e:
            print(f"Error fetching channel info for {channel_id}: {e}")
        return None

class TubeArchivistService:
    def __init__(self, base_url, token):
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.headers = {
            'Authorization': f'Token {token}',
            'Content-Type': 'application/json'
        }
    
    def get_channels(self):
        """Get all channels from TubeArchivist"""
        try:
            response = requests.get(
                f"{self.base_url}/api/channel/",
                headers=self.headers
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Error fetching TubeArchivist channels: {e}")
            return None
    
    def get_channel_videos(self, channel_id):
        """Get video count for a specific channel"""
        try:
            response = requests.get(
                f"{self.base_url}/api/video/?channel={channel_id}",
                headers=self.headers
            )
            response.raise_for_status()
            data = response.json()
            return len(data.get('data', []))
        except Exception as e:
            print(f"Error fetching videos for channel {channel_id}: {e}")
            return 0

class DatabaseManager:
    def __init__(self, db_path='data/channels.db'):
        self.db_path = db_path
    
    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def update_channel(self, channel_data, source='youtube'):
        """Update or insert channel data"""
        conn = self.get_connection()
        try:
            # Check if channel exists
            existing = conn.execute(
                "SELECT id FROM channels WHERE channel_id = ?",
                (channel_data['channel_id'],)
            ).fetchone()
            
            if existing:
                # Update existing channel
                if source == 'youtube':
                    conn.execute("""
                        UPDATE channels 
                        SET name = ?, icon_url = ?, youtube_video_count = ?, 
                            is_in_youtube = 1, last_updated = CURRENT_TIMESTAMP
                        WHERE channel_id = ?
                    """, (
                        channel_data['name'], 
                        channel_data['icon_url'],
                        channel_data['video_count'],
                        channel_data['channel_id']
                    ))
                else:  # tubearchivist
                    conn.execute("""
                        UPDATE channels 
                        SET tubearchivist_video_count = ?, 
                            is_in_tubearchivist = 1, last_updated = CURRENT_TIMESTAMP
                        WHERE channel_id = ?
                    """, (
                        channel_data['video_count'],
                        channel_data['channel_id']
                    ))
            else:
                # Insert new channel
                if source == 'youtube':
                    conn.execute("""
                        INSERT INTO channels (channel_id, name, icon_url, youtube_video_count, is_in_youtube)
                        VALUES (?, ?, ?, ?, 1)
                    """, (
                        channel_data['channel_id'],
                        channel_data['name'],
                        channel_data['icon_url'],
                        channel_data['video_count']
                    ))
                else:  # tubearchivist
                    conn.execute("""
                        INSERT INTO channels (channel_id, name, tubearchivist_video_count, is_in_tubearchivist)
                        VALUES (?, ?, ?, 1)
                    """, (
                        channel_data['channel_id'],
                        channel_data['name'],
                        channel_data['video_count']
                    ))
            
            conn.commit()
        finally:
            conn.close()
    
    def reset_source_flags(self, source='youtube'):
        """Reset flags before sync to identify removed channels"""
        conn = self.get_connection()
        try:
            if source == 'youtube':
                conn.execute("UPDATE channels SET is_in_youtube = 0")
            else:
                conn.execute("UPDATE channels SET is_in_tubearchivist = 0")
            conn.commit()
        finally:
            conn.close()
    
    def get_all_channels(self, filter_type='all'):
        """Get all channels with optional filtering"""
        conn = self.get_connection()
        try:
            query = "SELECT * FROM channels WHERE 1=1"
            params = []
            
            if filter_type == 'youtube':
                query += " AND is_in_youtube = 1"
            elif filter_type == 'tubearchivist':
                query += " AND is_in_tubearchivist = 1"
            elif filter_type == 'both':
                query += " AND is_in_youtube = 1 AND is_in_tubearchivist = 1"
            
            query += " ORDER BY name"
            
            return [dict(row) for row in conn.execute(query, params).fetchall()]
        finally:
            conn.close()