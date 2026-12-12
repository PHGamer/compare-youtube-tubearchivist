from flask import Flask, render_template, jsonify, request
import sqlite3
import os
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')

# Database configuration
DATABASE = os.environ.get('DATABASE', 'data/channels.db')

def get_db_connection():
    # Ensure data directory exists with proper permissions
    data_dir = os.path.dirname(DATABASE) if os.path.dirname(DATABASE) else '.'
    os.makedirs(data_dir, exist_ok=True)
    
    # Try to ensure writable permissions
    try:
        if os.path.exists(data_dir):
            os.chmod(data_dir, 0o755)
    except (OSError, PermissionError):
        pass  # Ignore permission errors, container might handle this
    
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def get_config_value(key, default=None):
    """Get configuration value from database, fallback to environment variable, then default"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT value FROM config WHERE key = ?', (key,))
        result = cursor.fetchone()
        conn.close()
        if result:
            return result[0]
    except:
        pass
    return os.environ.get(key.upper(), default)

def set_config_value(key, value):
    """Set configuration value in database"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)', (key, value))
    conn.commit()
    conn.close()

def init_db():
    """Initialize the database with required tables"""
    conn = get_db_connection()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            icon_url TEXT,
            youtube_video_count INTEGER DEFAULT 0,
            tubearchivist_video_count INTEGER DEFAULT 0,
            is_in_youtube BOOLEAN DEFAULT 0,
            is_in_tubearchivist BOOLEAN DEFAULT 0,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE TABLE IF NOT EXISTS sync_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sync_type TEXT NOT NULL,
            sync_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            success BOOLEAN DEFAULT 1,
            error_message TEXT
        );
        
        CREATE TABLE IF NOT EXISTS tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service TEXT NOT NULL UNIQUE,
            access_token TEXT,
            refresh_token TEXT,
            token_expiry TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS tubearchivist_instances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            url TEXT NOT NULL,
            public_url TEXT,
            host_header TEXT,
            token TEXT NOT NULL,
            enabled BOOLEAN DEFAULT 1,
            last_synced TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS tubearchivist_channel_presence (
            instance_id INTEGER NOT NULL,
            channel_id TEXT NOT NULL,
            video_count INTEGER DEFAULT 0,
            PRIMARY KEY (instance_id, channel_id),
            FOREIGN KEY (instance_id) REFERENCES tubearchivist_instances(id) ON DELETE CASCADE
        );
    ''')
    
    # Initialize default config values
    cursor = conn.cursor()
    defaults = {
        'tubearchivist_url': 'http://localhost:8000',
        'tubearchivist_host': 'localhost',
        'tubearchivist_token': '',
        'channel_list_mode': 'paginated'
    }
    
    for key, default_value in defaults.items():
        cursor.execute('SELECT key FROM config WHERE key = ?', (key,))
        if not cursor.fetchone():
            cursor.execute('INSERT INTO config (key, value) VALUES (?, ?)', (key, default_value))
    
    conn.commit()

    # Migrate legacy single-instance configuration into the instance table.
    cursor.execute("SELECT COUNT(*) FROM tubearchivist_instances")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT value FROM config WHERE key = 'tubearchivist_url'")
        url_row = cursor.fetchone()
        cursor.execute("SELECT value FROM config WHERE key = 'tubearchivist_host'")
        host_row = cursor.fetchone()
        cursor.execute("SELECT value FROM config WHERE key = 'tubearchivist_token'")
        token_row = cursor.fetchone()
        url = url_row[0] if url_row else 'http://localhost:8000'
        host = host_row[0] if host_row else 'localhost'
        token = token_row[0] if token_row else os.environ.get('TUBEARCHIVIST_TOKEN', '')
        if token:
            cursor.execute("""
                INSERT INTO tubearchivist_instances (name, url, public_url, host_header, token, enabled)
                VALUES ('TubeArchivist', ?, 'http://macro-nas.local:8000', ?, ?, 1)
            """, (url, host, token))

    conn.commit()

    # Migrate existing instance rows to include a public browser URL.
    instance_columns = {row[1] for row in cursor.execute("PRAGMA table_info(tubearchivist_instances)")}
    if 'public_url' not in instance_columns:
        try:
            cursor.execute("ALTER TABLE tubearchivist_instances ADD COLUMN public_url TEXT")
        except sqlite3.OperationalError as exc:
            if 'duplicate column name' not in str(exc).lower():
                raise

    for row in cursor.execute("SELECT id, name, url, public_url FROM tubearchivist_instances"):
        public_url = row[3]
        if not public_url:
            if 'ext1' in (row[1] or '').lower():
                public_url = 'http://macro-nas-ext1.local:8000'
            else:
                public_url = 'http://macro-nas.local:8000'
        cursor.execute("UPDATE tubearchivist_instances SET public_url = ? WHERE id = ?", (public_url.rstrip('/'), row[0]))

    conn.commit()
    conn.close()

@app.route('/')
def index():
    """Main page showing channel comparison table"""
    return render_template('index.html')

@app.route('/api/channels')
def get_channels():
    """API endpoint to get channels with filtering and pagination"""
    filter_type = request.args.get('filter', 'all')
    sort_by = request.args.get('sort', 'name')
    sort_order = request.args.get('order', 'asc')

    conn = get_db_connection()

    where_clause = " WHERE 1=1"
    if filter_type == 'youtube':
        where_clause += " AND is_in_youtube = 1 AND is_in_tubearchivist = 0"
    elif filter_type == 'tubearchivist':
        where_clause += " AND is_in_tubearchivist = 1 AND is_in_youtube = 0"
    elif filter_type == 'both':
        where_clause += " AND is_in_youtube = 1 AND is_in_tubearchivist = 1"

    filter_params = []
    name_query = (request.args.get('q') or '').strip()
    if name_query:
        where_clause += " AND LOWER(name) LIKE LOWER(?)"
        filter_params.append(f'%{name_query}%')

    status_filter = (request.args.get('status') or '').strip()
    if status_filter == 'both':
        where_clause += " AND is_in_youtube = 1 AND is_in_tubearchivist = 1"
    elif status_filter == 'youtube':
        where_clause += " AND is_in_youtube = 1 AND is_in_tubearchivist = 0"
    elif status_filter == 'tubearchivist':
        where_clause += " AND is_in_tubearchivist = 1 AND is_in_youtube = 0"

    import re

    for column, raw_value in (
        ('youtube_video_count', request.args.get('youtube_video_count')),
        ('tubearchivist_video_count', request.args.get('tubearchivist_video_count')),
    ):
        raw_value = (raw_value or '').strip()
        if not raw_value:
            continue
        for token in raw_value.replace(' ', '').split(','):
            match = re.match(r'^([<>]=?|=)?(\d+)$', token)
            if not match:
                continue
            operator = match.group(1) or '='
            sql_operator = {'=': '=', '>': '>', '>=': '>=', '<': '<', '<=': '<='}[operator]
            where_clause += f" AND {column} {sql_operator} ?"
            filter_params.append(int(match.group(2)))

    total = conn.execute("SELECT COUNT(*) FROM channels" + where_clause, filter_params).fetchone()[0]

    valid_sorts = ['name', 'youtube_video_count', 'tubearchivist_video_count', 'last_updated']
    if sort_by not in valid_sorts:
        sort_by = 'name'

    query = "SELECT * FROM channels" + where_clause
    query += f" ORDER BY {sort_by}"
    if sort_order.lower() == 'desc':
        query += " DESC"

    if request.args.get('limit') == '0':
        limit = 0
        offset = 0
        channels = conn.execute(query, filter_params).fetchall()
    else:
        limit = min(max(request.args.get('limit', type=int, default=50), 1), 200)
        offset = max(request.args.get('offset', type=int, default=0), 0)
        channels = conn.execute(query + " LIMIT ? OFFSET ?", filter_params + [limit, offset]).fetchall()

    channel_rows = [dict(channel) for channel in channels]

    if channel_rows:
        channel_ids = [row['channel_id'] for row in channel_rows]
        placeholders = ','.join('?' for _ in channel_ids)
        presence_rows = conn.execute(f"""
            SELECT p.channel_id, i.id, i.name, i.public_url
            FROM tubearchivist_channel_presence p
            JOIN tubearchivist_instances i ON i.id = p.instance_id
            WHERE p.channel_id IN ({placeholders}) AND i.enabled = 1
            ORDER BY i.name
        """, channel_ids).fetchall()

        presence_by_channel = {}
        for presence in presence_rows:
            presence_by_channel.setdefault(presence['channel_id'], []).append({
                'id': presence['id'],
                'name': presence['name'],
                'public_url': (presence['public_url'] or '').rstrip('/')
            })

        for row in channel_rows:
            row['tubearchivist_instances'] = presence_by_channel.get(row['channel_id'], [])

    conn.close()

    return jsonify({
        'channels': channel_rows,
        'total': total,
        'limit': limit,
        'offset': offset
    })

@app.route('/api/auth/status')
def get_auth_status():
    """Check YouTube authentication status"""
    try:
        from youtube_sync import YouTubeSync
        yt_sync = YouTubeSync()
        is_authenticated = yt_sync.is_authenticated()
        
        if is_authenticated:
            return jsonify({
                'authenticated': True,
                'message': 'YouTube authentication is valid'
            })
        else:
            return jsonify({
                'authenticated': False,
                'message': 'YouTube authentication required'
            })
    except Exception as e:
        return jsonify({
            'authenticated': False,
            'error': str(e)
        }), 500

@app.route('/api/auth/url')
def get_auth_url():
    """Get YouTube OAuth authorization URL"""
    try:
        from youtube_sync import YouTubeSync
        yt_sync = YouTubeSync()
        auth_url = yt_sync.get_auth_url()
        
        return jsonify({
            'auth_url': auth_url,
            'message': 'Visit this URL to authorize the application'
        })
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500

@app.route('/api/auth/code', methods=['POST'])
def submit_auth_code():
    """Submit authorization code from OAuth flow"""
    try:
        data = request.get_json()
        auth_code = data.get('code')
        
        if not auth_code:
            return jsonify({
                'error': 'Authorization code is required'
            }), 400
        
        from youtube_sync import YouTubeSync
        yt_sync = YouTubeSync()
        success = yt_sync.authenticate_with_code(auth_code)
        
        if success:
            return jsonify({
                'success': True,
                'message': 'YouTube authentication successful'
            })
        else:
            return jsonify({
                'error': 'Authentication failed'
            }), 400
            
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500

@app.route('/api/sync/youtube', methods=['POST'])
def sync_youtube():
    """Sync YouTube subscriptions"""
    try:
        from youtube_sync import YouTubeSync
        
        sync = YouTubeSync()
        result = sync.sync_subscriptions()
        
        conn = get_db_connection()
        conn.execute(
            "INSERT INTO sync_history (sync_type, success, error_message) VALUES (?, ?, ?)",
            ('youtube', result['success'], result.get('error'))
        )
        conn.commit()
        conn.close()
        
        if result['success']:
            return jsonify({
                'success': True, 
                'message': result['message'],
                'channels_synced': result['channels_synced']
            })
        else:
            return jsonify({'error': result['error']}), 500
        
    except Exception as e:
        conn = get_db_connection()
        conn.execute(
            "INSERT INTO sync_history (sync_type, success, error_message) VALUES (?, ?, ?)",
            ('youtube', False, str(e))
        )
        conn.commit()
        conn.close()
        
        return jsonify({'error': str(e)}), 500

@app.route('/api/sync/tubearchivist', methods=['POST'])
def sync_tubearchivist():
    """Sync all enabled TubeArchivist instances and aggregate their channel presence."""
    try:
        from tubearchivist_sync import TubeArchivistSync

        conn = get_db_connection()
        instances = conn.execute("""
            SELECT id, name, url, host_header, token
            FROM tubearchivist_instances
            WHERE enabled = 1
        """).fetchall()

        if not instances:
            conn.close()
            return jsonify({'error': 'No TubeArchivist instances configured.'}), 400

        conn.execute("DELETE FROM tubearchivist_channel_presence")
        conn.execute("UPDATE channels SET is_in_tubearchivist = 0")
        conn.commit()

        total_synced = 0
        instance_results = []

        for instance in instances:
            sync = TubeArchivistSync(
                base_url=instance['url'],
                token=instance['token'],
                host_header=instance['host_header'] or instance['name']
            )
            try:
                channels = sync.get_all_channels()
            except Exception as exc:
                instance_results.append({'name': instance['name'], 'success': False, 'error': str(exc)})
                continue

            for channel in channels:
                channel_id = channel.get('channel_id')
                if not channel_id:
                    continue
                video_count = sync.get_video_count_for_channel(channel_id)
                conn.execute("""
                    INSERT OR REPLACE INTO tubearchivist_channel_presence
                    (instance_id, channel_id, video_count)
                    VALUES (?, ?, ?)
                """, (instance['id'], channel_id, video_count))

                existing = conn.execute(
                    "SELECT id FROM channels WHERE channel_id = ?", (channel_id,)
                ).fetchone()
                name = channel.get('channel_name', 'Unknown')
                if existing:
                    conn.execute("""
                        UPDATE channels
                        SET name = COALESCE(NULLIF(name, ''), ?),
                            tubearchivist_video_count = ?,
                            is_in_tubearchivist = 1,
                            last_updated = CURRENT_TIMESTAMP
                        WHERE channel_id = ?
                    """, (name, video_count, channel_id))
                else:
                    conn.execute("""
                        INSERT INTO channels
                        (channel_id, name, tubearchivist_video_count, is_in_tubearchivist)
                        VALUES (?, ?, ?, 1)
                    """, (channel_id, name, video_count))

            conn.execute("""
                UPDATE tubearchivist_instances
                SET last_synced = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (instance['id'],))
            conn.commit()

            total_synced += len(channels)
            instance_results.append({'name': instance['name'], 'success': True, 'channels_synced': len(channels)})

        conn.close()

        success_count = sum(1 for item in instance_results if item['success'])
        if success_count == 0:
            return jsonify({'error': 'All TubeArchivist instances failed.', 'instances': instance_results}), 500

        return jsonify({
            'success': True,
            'message': f'Synced {success_count} TubeArchivist instance(s).',
            'channels_synced': total_synced,
            'instances': instance_results
        })

    except Exception as e:
        print(f"TubeArchivist sync error: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/generate-list', methods=['POST'])
def generate_channel_list():
    """Generate channel list for TubeArchivist import"""
    data = request.get_json()
    channel_ids = data.get('channel_ids', [])
    
    if not channel_ids:
        return jsonify({'error': 'No channels selected'}), 400
    
    conn = get_db_connection()
    placeholders = ','.join(['?' for _ in channel_ids])
    query = f"SELECT channel_id, name FROM channels WHERE id IN ({placeholders})"
    channels = conn.execute(query, channel_ids).fetchall()
    conn.close()
    
    # Generate list in format suitable for TubeArchivist
    channel_list = [dict(channel) for channel in channels]
    
    return jsonify({
        'channels': channel_list,
        'formatted_list': '\n'.join([f"https://youtube.com/channel/{ch['channel_id']}" for ch in channel_list])
    })

@app.route('/api/channels/<int:channel_id>', methods=['DELETE'])
def delete_channel(channel_id):
    """Delete a channel from the database"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if channel exists
        cursor.execute('SELECT id, name FROM channels WHERE id = ?', (channel_id,))
        channel = cursor.fetchone()

        if not channel:
            conn.close()
            return jsonify({'error': 'Channel not found'}), 404

        # Delete the channel
        cursor.execute('DELETE FROM channels WHERE id = ?', (channel_id,))
        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': f"Channel '{channel['name']}' deleted successfully"
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/settings', methods=['GET'])
def get_settings():
    """Get current configuration settings"""
    try:
        settings = {
            'channel_list_mode': get_config_value('channel_list_mode', 'paginated')
        }
        return jsonify({"success": True, "settings": settings})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/settings', methods=['POST'])
def update_settings():
    """Update application display configuration settings"""
    try:
        data = request.json or {}

        if data.get('channel_list_mode') in ('paginated', 'full'):
            set_config_value('channel_list_mode', data['channel_list_mode'])

        return jsonify({"success": True, "message": "Settings updated successfully"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
@app.route('/api/youtube/account-info')
def get_youtube_account_info():
    """Get current YouTube account information"""
    try:
        from youtube_sync import YouTubeSync
        yt_sync = YouTubeSync()
        
        if not yt_sync.authenticate():
            return jsonify({
                'authenticated': False,
                'message': 'Not authenticated'
            })
        
        service = yt_sync.service
        request_obj = service.channels().list(
            part='snippet,statistics',
            mine=True
        )
        response = request_obj.execute()
        
        if response.get('items'):
            channel = response['items'][0]
            snippet = channel['snippet']
            stats = channel.get('statistics', {})
            
            return jsonify({
                'authenticated': True,
                'channel': {
                    'title': snippet['title'],
                    'handle': snippet.get('customUrl', 'N/A'),
                    'subscriber_count': stats.get('subscriberCount', 'N/A'),
                    'channel_id': channel['id']
                }
            })
        else:
            return jsonify({
                'authenticated': True,
                'channel': None,
                'message': 'No channel found'
            })
            
    except Exception as e:
        return jsonify({
            'authenticated': False,
            'error': str(e)
        }), 500

@app.route('/api/youtube/clear-auth', methods=['POST'])
def clear_youtube_auth():
    """Clear YouTube authentication to force re-authentication"""
    try:
        conn = get_db_connection()
        conn.execute("DELETE FROM tokens WHERE service = 'youtube'")
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'YouTube authentication cleared. You can now re-authenticate with a different account.'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
@app.route('/settings')
def settings_page():
    """Settings page"""
    return render_template('settings.html')

@app.route('/api/tubearchivist/instances', methods=['GET'])
def get_tubearchivist_instances():
    """Get all TubeArchivist instances"""
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT id, name, url, public_url, host_header, enabled, last_synced
        FROM tubearchivist_instances
        ORDER BY name
    """).fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])

@app.route('/api/tubearchivist/instances', methods=['POST'])
def add_tubearchivist_instance():
    """Add a new TubeArchivist instance"""
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    url = (data.get('url') or '').strip().rstrip('/')
    public_url = (data.get('public_url') or '').strip().rstrip('/')
    token = (data.get('token') or '').strip()
    host_header = (data.get('host_header') or '').strip()
    if not name or not url or not public_url or not token:
        return jsonify({'error': 'Name, sync URL, public URL, and token are required.'}), 400

    conn = get_db_connection()
    cursor = conn.execute("""
        INSERT INTO tubearchivist_instances (name, url, public_url, host_header, token, enabled)
        VALUES (?, ?, ?, ?, ?, 1)
    """, (name, url, public_url, host_header, token))
    instance_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'id': instance_id})

@app.route('/api/tubearchivist/instances/<int:instance_id>', methods=['PUT', 'DELETE'])
def update_tubearchivist_instance(instance_id):
    """Update or delete a TubeArchivist instance"""
    conn = get_db_connection()
    if request.method == 'DELETE':
        conn.execute("DELETE FROM tubearchivist_instances WHERE id = ?", (instance_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True})

    data = request.get_json() or {}
    existing = conn.execute("SELECT token, public_url FROM tubearchivist_instances WHERE id = ?", (instance_id,)).fetchone()
    if not existing:
        conn.close()
        return jsonify({'error': 'TubeArchivist instance not found.'}), 404

    token = (data.get('token') or '').strip() or existing['token']
    public_url = (data.get('public_url') or '').strip().rstrip('/') or (existing['public_url'] or '').rstrip('/')
    conn.execute("""
        UPDATE tubearchivist_instances
        SET name = ?, url = ?, public_url = ?, host_header = ?, token = ?, enabled = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (
        (data.get('name') or '').strip(),
        (data.get('url') or '').strip().rstrip('/'),
        public_url,
        (data.get('host_header') or '').strip(),
        token,
        1 if data.get('enabled', True) else 0,
        instance_id
    ))
    conn.commit()
    conn.close()
    return jsonify({'success': True})
    
if __name__ == '__main__':
    # Create icons directory for storing channel thumbnails
    os.makedirs('static/icons', exist_ok=True)
    
    # Initialize database
    init_db()
    
    # Run the app
    app.run(host='0.0.0.0', port=5000, debug=True)

# Initialize database when module is imported (for gunicorn)
init_db()