# YouTube vs TubeArchivist Channel Comparison

A web application that synchronizes and compares your YouTube subscriptions with TubeArchivist channels, helping you manage and track your video collections.

## Features

- 🔄 **Sync YouTube Subscriptions**: Connect to YouTube API to fetch your subscribed channels
- 🎞️ **TubeArchivist Integration**: Sync with TubeArchivist to see archived channels
- 📊 **Comparison Table**: View channels side-by-side with video counts and status
- 🔍 **Filtering Options**: Filter by YouTube-only, TubeArchivist-only, or both
- 📝 **Channel List Generation**: Generate lists for TubeArchivist bulk import
- 🐳 **Docker Support**: Easy deployment with Docker and Docker Compose

## Quick Start with Docker

1. **Clone and setup environment**:
   ```bash
   git clone <your-repo>
   cd compare-yt-ta
   cp .env.example .env
   ```

2. **Configure environment variables** in `.env`:
   ```env
   TUBEARCHIVIST_TOKEN=your_tubearchivist_token_here
   TUBEARCHIVIST_URL=http://localhost:8000
   YOUTUBE_API_KEY=your_youtube_api_key_here
   SECRET_KEY=your_secret_key_here
   ```

3. **Setup YouTube OAuth** (for subscription access):
   - Download `credentials.json` from Google Cloud Console
   - Place it in the project root

4. **Run with Docker Compose**:
   ```bash
   docker-compose up -d
   ```

5. **Access the application**: http://localhost:5000

## Manual Setup

### Prerequisites

- Python 3.11+
- TubeArchivist instance running
- YouTube Data API credentials
- TubeArchivist API token

### Installation

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Setup environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

3. **Setup YouTube API**:
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create a project and enable YouTube Data API v3
   - Create OAuth 2.0 credentials
   - Download as `credentials.json`

4. **Get TubeArchivist API Token**:
   - Login to TubeArchivist web interface
   - Go to Settings → API
   - Create new token

5. **Run the application**:
   ```bash
   python app.py
   ```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `TUBEARCHIVIST_TOKEN` | API token from TubeArchivist | Required |
| `TUBEARCHIVIST_URL` | TubeArchivist instance URL | `http://localhost:8000` |
| `YOUTUBE_API_KEY` | YouTube Data API key | Required |
| `SECRET_KEY` | Flask secret key | `dev-secret-key` |
| `DATABASE` | SQLite database path | `channels.db` |
| `FLASK_ENV` | Flask environment | `development` |

### YouTube API Setup

1. **Create Google Cloud Project**:
   - Visit [Google Cloud Console](https://console.cloud.google.com/)
   - Create new project or select existing one

2. **Enable YouTube Data API v3**:
   - Go to APIs & Services → Library
   - Search for "YouTube Data API v3"
   - Enable the API

3. **Create OAuth 2.0 Credentials**:
   - Go to APIs & Services → Credentials
   - Create OAuth 2.0 Client ID
   - Application type: Desktop application
   - Download the JSON file as `credentials.json`

### TubeArchivist Setup

1. **Access TubeArchivist Settings**:
   - Login to your TubeArchivist web interface
   - Navigate to Settings → API

2. **Create API Token**:
   - Generate a new API token
   - Copy the token to your `.env` file

## Usage

### Syncing Data

1. **YouTube Sync**: 
   - Click "Sync YouTube" to authenticate and fetch subscriptions
   - First run will open browser for OAuth authentication

2. **TubeArchivist Sync**:
   - Click "Sync TubeArchivist" to fetch archived channels
   - Requires valid API token

3. **Sync Both**:
   - Click "Sync Both" to update both sources

### Filtering and Sorting

- **Filter Options**:
  - All Channels: Show all synced channels
  - YouTube Only: Channels only in YouTube subscriptions
  - TubeArchivist Only: Channels only in TubeArchivist
  - In Both: Channels present in both systems

- **Sorting**: Click column headers to sort by:
  - Channel name
  - YouTube video count
  - TubeArchivist video count

### Generating Lists

1. **Select Channels**: Use checkboxes to select desired channels
2. **Generate List**: Click "Generate List" button
3. **Copy URLs**: Copy the generated channel URLs
4. **Import to TubeArchivist**: Use URLs for bulk channel import

## Docker Deployment

### Using Docker Compose (Recommended)

```bash
# Clone repository
git clone <your-repo>
cd compare-yt-ta

# Setup environment
cp .env.example .env
# Edit .env with your tokens

# Place YouTube credentials
# Download credentials.json to project root

# Start services
docker-compose up -d

# View logs
docker-compose logs -f
```

### Using Docker Only

```bash
# Build image
docker build -t compare-yt-ta .

# Run container
docker run -d \
  -p 5000:5000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/static/icons:/app/static/icons \
  -v $(pwd)/credentials.json:/app/credentials.json:ro \
  -e TUBEARCHIVIST_TOKEN=your_token \
  -e TUBEARCHIVIST_URL=http://localhost:8000 \
  --name compare-yt-ta \
  compare-yt-ta
```

## Project Structure

```
compare-yt-ta/
├── app.py                 # Main Flask application
├── services.py           # Database and API service classes
├── youtube_sync.py       # YouTube API integration
├── tubearchivist_sync.py # TubeArchivist API integration
├── requirements.txt      # Python dependencies
├── Dockerfile           # Docker image configuration
├── docker-compose.yml   # Docker Compose setup
├── .env.example        # Environment variables template
├── .gitignore          # Git ignore rules
├── templates/
│   └── index.html      # Main web interface
├── static/
│   ├── css/
│   │   └── style.css   # Custom styles
│   ├── js/
│   │   └── app.js      # Frontend JavaScript
│   └── icons/          # Downloaded channel icons
└── data/               # SQLite database storage
```

## API Endpoints

- `GET /` - Main web interface
- `GET /api/channels` - Get channels with filtering/sorting
- `POST /api/sync/youtube` - Trigger YouTube sync
- `POST /api/sync/tubearchivist` - Trigger TubeArchivist sync
- `POST /api/generate-list` - Generate channel list for import

## Troubleshooting

### Common Issues

1. **YouTube Authentication Failed**:
   - Ensure `credentials.json` is properly downloaded from Google Cloud
   - Check that YouTube Data API v3 is enabled
   - Verify OAuth consent screen is configured

2. **TubeArchivist Connection Error**:
   - Verify TubeArchivist URL is accessible
   - Check API token is valid and not expired
   - Ensure TubeArchivist API is enabled

3. **Permission Errors**:
   - Check file permissions for database and icon directories
   - Ensure Docker volumes are properly mounted

### Database Issues

**Reset Database**:
```bash
# Stop application
docker-compose down

# Remove database
rm data/channels.db

# Restart and sync
docker-compose up -d
```

## Maintenance Scripts

The repository includes command-line tools for diagnosing and manually correcting subscription data.

Run these scripts directly on the host, or execute them inside the container with `docker exec` after rebuilding the image.

| Script | Purpose | Example |
|--------|---------|---------|
| `check_channel.py` | Search the database for channels by name | `python check_channel.py Martina` |
| `search_kimchi.py` | Search the database for one or more name fragments | `python search_kimchi.py Kimchi Martina` |
| `check_handle.py` | Resolve a YouTube handle to a channel ID and check database status | `python check_handle.py @eatyourkimchi` |
| `check_subscription.py` | Check whether a channel exists and whether it is in your YouTube subscriptions | `python check_subscription.py UCxxxxxxxxxxxxxxxxxxxxxx` |
| `add_channel_manual.py` | Add or update a YouTube channel manually in the local database | `python add_channel_manual.py UCxxxxxxxxxxxxxxxxxxxxxx` |

Inside Docker:

```bash
docker compose up -d --build
docker exec compare-yt-ta python check_channel.py Martina
docker exec compare-yt-ta python check_handle.py @eatyourkimchi
docker exec compare-yt-ta python search_kimchi.py Kimchi Martina
```

These scripts use `data/channels.db` by default. Override the database path with `--database` in `check_handle.py` and `search_kimchi.py` when needed.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

MIT License - see LICENSE file for details.

## Support

For issues and questions:
- Check the troubleshooting section
- Review TubeArchivist and YouTube API documentation
- Open an issue on GitHub

## Automated Docker Releases

GitHub Actions builds and publishes Docker images to GitHub Container Registry.

- Every push to `main` publishes `ghcr.io/phgamer/compare-youtube-tubearchivist:latest` and a Git SHA tag.
- Pull requests build the image but do not publish it.
- A semantic-version tag publishes versioned tags. For example:

```bash
git tag v1.1.0
git push origin v1.1.0
```

This publishes tags such as `1.1.0`, `1.1`, `1`, and `latest`.

Pull a specific released image on the NAS:

```bash
docker pull ghcr.io/phgamer/compare-youtube-tubearchivist:v1.1.0
```

The workflow uses the automatic `GITHUB_TOKEN` and does not require registry credentials to be stored in this repository.

## Multiple TubeArchivist Locations

The application can sync multiple TubeArchivist installations. Each location is configured on the Settings page under **TubeArchivist Locations**.

Each location uses two URLs:

- **Container sync URL**: Reachable from inside the application container or Podman network. Example: `http://172.18.9.33:8000` or `http://host.containers.internal:8000`.
- **Public browser URL**: Reachable from a browser on the user's computer. Example: `http://macro-nas.local:8000` or `http://macro-nas-ext1.local:8000`.

Do not use a container-only address such as `host.containers.internal` or `host.docker.internal` as the public browser URL. The browser cannot resolve container network aliases.

The **Host header** should match the TubeArchivist hostname expected by virtual-host or reverse-proxy configuration. The API token belongs to that specific TubeArchivist instance.

During a sync, each enabled location is queried independently. Channel presence is stored per instance, so a channel can point to multiple named TubeArchivist locations when it exists in more than one installation.