# forms/update_stats.py  (next to wsgi.py)
import sys
import tempfile
import urllib.error
import urllib.request
import truststore
from webapp import create_app
from webapp.extensions import db
from webapp.importer import import_players, import_teams
from webapp.queries import current_season

# To use type python update_stats.py for current season
# Use python update_stats.py 2025 for a specific season

truststore.inject_into_ssl()   # check HTTPS certificates through Windows, like a browser

URL = (
    "https://github.com/nflverse/nflverse-data/releases/download/"
    "stats_player/stats_player_week_{season}.csv"
)
SCHEDULE_URL = "https://github.com/nflverse/nfldata/raw/master/data/games.csv"
TEAMS_URL = "https://github.com/nflverse/nflverse-data/releases/download/teams/teams_colors_logos.csv"

def download(url):
    print(f"Downloading {url}")
    try:
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
            with urllib.request.urlopen(url, timeout=60) as response:
                tmp.write(response.read())
        return tmp.name
    except urllib.error.HTTPError as e:
        sys.exit(f"Download failed: HTTP {e.code} for {url}")
    except urllib.error.URLError as e:
        sys.exit(f"Download failed: {e.reason}")

def main():
    season = int(sys.argv[1]) if len(sys.argv) > 1 else current_season()
    path = download(URL.format(season=season))
    schedule_path = download(SCHEDULE_URL)
    teams_path = download(TEAMS_URL)

    app = create_app()
    with app.app_context():
        try:
            import_teams(teams_path)
            added, updated, skipped = import_players(path, schedule_path)
        except Exception:
            db.session.rollback()
            raise
    print(f"Done: {added} added, {updated} updated, {skipped} skipped")

if __name__ == "__main__":
    main()