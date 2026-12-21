# webapp/importer.py
import csv
from datetime import date
from .extensions import db
from .models import Player, Game, ScheduledGame, Team
from .queries import to_int

BANNER_BG = "#13241B"   # --night in style.css, behind the team color on the player banner

def _luminance(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

def visible_color(colors, background=BANNER_BG, min_ratio=1.35):   # a big slab reads at low contrast; only near-black colors get swapped
    """First team color that stands out from the banner background, or None."""
    bg = _luminance(background)
    for c in colors:
        if c and len(c) == 7 and c.startswith("#"):
            lighter, darker = sorted((_luminance(c), bg), reverse=True)
            if (lighter + 0.05) / (darker + 0.05) >= min_ratio:
                return c.upper()
    return None

assert visible_color(["#000000", "#A5ACAF"]) == "#A5ACAF"   # Raiders: black is skipped for silver
assert visible_color(["#AA0000"]) == "#AA0000"             # 49ers red is kept
assert visible_color(["#000000"]) is None

def import_teams(path):
    """Add or update every team from nflverse's teams_colors_logos.csv."""
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            team = db.session.get(Team, row["team_abbr"]) or Team(abbr=row["team_abbr"])
            team.name = row["team_name"]
            team.color = visible_color([row[f"team_color{n}"] for n in ("", "2", "3", "4")])
            team.logo = row["team_logo_espn"] or None
            db.session.add(team)
    db.session.commit()

NAME_COLUMN = "player_display_name"            # or "player_display_name"
POSITIONS = ("QB", "RB", "WR", "TE")
SUM_FIELDS = ["passing_yards", "rushing_yards", "receiving_yards"]
TD_FIELDS = ["passing_tds", "rushing_tds", "receiving_tds"]   # your call, see below
USAGE_FIELDS = ["completions", "attempts", "carries", "receptions", "targets"]

def load_schedule(path):
    with open(path, newline="", encoding="utf-8") as f:
        return {row["game_id"]: row for row in csv.DictReader(f)}

def import_players(path, schedule_path):
    schedule = load_schedule(schedule_path)
    totals = {}
    games = []
    skipped = 0

    # Pass 1: collect each game and add up season totals
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["season_type"] != "REG" or row["position"] not in POSITIONS:
                continue

            name = (row[NAME_COLUMN] or "").strip()
            team = (row["team"] or "").strip()
            season = to_int(row["season"], default=None)
            if not name or not team or season is None:
                skipped += 1
                continue

            week = to_int(row["week"], default=None)
            if week is not None:
                game = schedule.get(row["game_id"], {})
                home = row["game_id"].endswith("_" + team)   # game_id is SEASON_WEEK_AWAY_HOME
                ours, theirs = ("home_score", "away_score") if home else ("away_score", "home_score")
                games.append(Game(
                    name=name, team=team, season=season, week=week,
                    opponent=(row["opponent_team"] or "").strip(),
                    home=home,
                    game_id=row["game_id"],
                    team_score=to_int(game.get(ours), default=None),
                    opp_score=to_int(game.get(theirs), default=None),
                    weekday=game.get("weekday"),
                    gametime=game.get("gametime"),
                    roof=game.get("roof"),
                    temp=to_int(game.get("temp"), default=None),
                    wind=to_int(game.get("wind"), default=None),
                    touchdowns=sum(to_int(row[f]) for f in TD_FIELDS),
                    **{f: to_int(row[f]) for f in SUM_FIELDS + USAGE_FIELDS},
                ))

            bucket = totals.setdefault(
                (name, team, season),
                {"position": row["position"], "passing_yards": 0,
                 "rushing_yards": 0, "receiving_yards": 0, "touchdowns": 0},
            )
            for field in SUM_FIELDS:
                bucket[field] += to_int(row[field])
            bucket["touchdowns"] += sum(to_int(row[f]) for f in TD_FIELDS)
            bucket["headshot"] = (row.get("headshot_url") or "").strip() or bucket.get("headshot")   # keep the newest photo

    # Pass 2: insert new rows, update existing ones
    added = updated = 0
    for (name, team, season), stats in totals.items():
        player = Player.query.filter_by(name=name, team=team, season=season).first()
        if player:
            for field, value in stats.items():
                setattr(player, field, value)
            updated += 1
        else:
            db.session.add(Player(name=name, team=team, season=season, **stats))
            added += 1

    # Replace this file's seasons wholesale, so re-running the import never duplicates a week.
    seasons = {g.season for g in games}
    Game.query.filter(Game.season.in_(seasons)).delete(synchronize_session=False)
    db.session.add_all(games)
    # Store the whole regular-season schedule for these seasons, played and upcoming.
    ScheduledGame.query.filter(ScheduledGame.season.in_(seasons)).delete(synchronize_session=False)
    db.session.add_all(
        ScheduledGame(
            game_id=game_id,
            season=int(g["season"]),
            week=int(g["week"]),
            gameday=date.fromisoformat(g["gameday"]) if g["gameday"] else None,
            weekday=g["weekday"],
            gametime=g["gametime"],
            away_team=g["away_team"],
            home_team=g["home_team"],
            away_score=to_int(g["away_score"], default=None),
            home_score=to_int(g["home_score"], default=None),
            roof=g["roof"],
            stadium=g["stadium"],
            spread_line=float(g["spread_line"]) if g["spread_line"] else None,
        )
        for game_id, g in schedule.items()
        if g["game_type"] == "REG" and to_int(g["season"], default=None) in seasons
    )
    db.session.commit()
    return added, updated, skipped