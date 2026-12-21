from sqlalchemy import func, distinct
from datetime import date
from .extensions import db
from .models import Player, Game

def player_summary(names=None, season=None, position=None):
    query = db.session.query(
        Player.name,
        Player.position,
        Player.season,
        func.group_concat(distinct(Player.team)).label("teams"),
        func.sum(Player.passing_yards).label("passing_yards"),
        func.sum(Player.rushing_yards).label("rushing_yards"),
        func.sum(Player.receiving_yards).label("receiving_yards"),
        func.sum(Player.touchdowns).label("touchdowns"),
    )
    if names is not None:
        query = query.filter(Player.name.in_(names))
    if season is not None:
        query = query.filter(Player.season == season)
    if position is not None:
        query = query.filter(Player.position == position)
    return (
        query
        .group_by(Player.name, Player.position, Player.season)
        .order_by(Player.season.desc(), Player.name)
        .all()
    )

def current_season():
    today = date.today()
    return today.year if today.month >= 9 else today.year - 1

def normalize_username(value):
    return value.strip().lower()

def normalize_email(value):
    return value.strip().lower()

def to_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default

def defense_vs_position(season, position):
    """Per opponent: yards and TDs given up per game to one position, plus a rank (1 = gives up the least)."""
    yards = {"QB": Game.passing_yards, "RB": Game.rushing_yards + Game.receiving_yards}.get(position, Game.receiving_yards)
    rows = (
        db.session.query(
            Game.opponent,
            func.count(distinct(Game.game_id)).label("games"),
            func.sum(yards).label("yards"),
            func.sum(Game.touchdowns).label("tds"),
        )
        .join(Player, (Player.name == Game.name) & (Player.team == Game.team) & (Player.season == Game.season))
        .filter(Game.season == season, Player.position == position)
        .group_by(Game.opponent)
        .all()
    )
    per_game = {r.opponent: (float(r.yards) / r.games, float(r.tds) / r.games) for r in rows}
    ranked = sorted(per_game, key=lambda team: per_game[team][0])
    return {team: {"yards": y, "tds": td, "rank": ranked.index(team) + 1, "of": len(ranked)}
            for team, (y, td) in per_game.items()}

def week_scoreboard(season):
    """The current week's games (the first week with an unplayed game), and the teams in them."""
    from .models import ScheduledGame, Team
    open_week = (db.session.query(db.func.min(ScheduledGame.week))
                 .filter(ScheduledGame.season == season, ScheduledGame.home_score.is_(None)).scalar())
    week = open_week or db.session.query(db.func.max(ScheduledGame.week)).filter(ScheduledGame.season == season).scalar()
    if week is None:
        return None, [], {}
    games = (ScheduledGame.query.filter_by(season=season, week=week)
             .order_by(ScheduledGame.gameday, ScheduledGame.gametime, ScheduledGame.game_id).all())
    teams = {t.abbr: t for t in Team.query.all()}
    return week, games, teams
