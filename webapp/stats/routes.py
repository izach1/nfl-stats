# webapp/stats/routes.py
from flask import render_template, abort, redirect, request, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy.exc import IntegrityError
from . import stats
from ..extensions import db
from ..models import Player, Watchlist, Game, ScheduledGame, Team
from ..queries import player_summary, current_season, defense_vs_position
from ..importer import POSITIONS


# LIST PAGE: one combined line per player per season
@stats.route("/")
@login_required
def player_list():
    seasons = [s for (s,) in db.session.query(Player.season).distinct().order_by(Player.season.desc())]
    season = request.args.get("season", type=int)
    if season not in seasons:
        season = seasons[0] if seasons else None   # default to the newest season
    position = request.args.get("position")
    if position not in POSITIONS:
        position = None  # no filter = all positions
    rows = player_summary(season=season, position=position) if season else []
    return render_template("stats/player_list.html", rows=rows,
                           seasons=seasons, selected_season=season,
                           selected_position=position, positions=POSITIONS)


# DETAIL PAGE: the raw rows for one player (one per team per season)
@stats.route("/player/<name>")
@login_required
def player_detail(name):
    all_rows = (
        Player.query
        .filter_by(name=name)
        .order_by(Player.season.desc(), Player.team)
        .all()
    )
    if not all_rows:
        abort(404)

    seasons = sorted({r.season for r in all_rows}, reverse=True)
    season = request.args.get("season", type=int)
    if season not in seasons:
        season = None                        # no filter = all seasons

    rows = all_rows if season is None else [r for r in all_rows if r.season == season]

    log_season = season or current_season()
    games = Game.query.filter_by(name=name,season=log_season).order_by(Game.week).all()
    # Rest of this season's schedule for the team the player last played for
    latest = Game.query.filter_by(name=name).order_by(Game.season.desc(), Game.week.desc()).first()
    team = latest.team if latest else None
    upcoming = []
    defense = {}
    last_vs = {}
    if latest and latest.season == current_season():
        upcoming = (
            ScheduledGame.query
            .filter(ScheduledGame.season == latest.season,
                    ScheduledGame.home_score.is_(None),
                    (ScheduledGame.home_team == team) | (ScheduledGame.away_team == team))
            .order_by(ScheduledGame.week)
            .all()
        )
        defense = defense_vs_position(latest.season, all_rows[0].position)
        opponents = {s.away_team if s.home_team == team else s.home_team for s in upcoming}
        for g in Game.query.filter(Game.name == name, Game.opponent.in_(opponents)).order_by(Game.season, Game.week):
            last_vs[g.opponent] = g   # oldest first, so the most recent meeting wins
    following = Watchlist.query.filter_by(
        user_id=current_user.id, player_name=name
    ).first() is not None
    return render_template(
        "stats/player_detail.html",
        name=name, rows=rows, seasons=seasons,
        selected_season=season, following=following,
        games=games,
        upcoming=upcoming,
        team=team,
        team_info=db.session.get(Team, team) if team else None,
        headshot=next((r.headshot for r in all_rows if r.headshot), None),   # newest season first
        defense=defense,
        last_vs=last_vs,
    )

@stats.route("/follow/<name>", methods=["POST"])
@login_required
def follow_player(name):
    if not Player.query.filter_by(name=name).first():
        abort(404)

    entry = Watchlist.query.filter_by(
        user_id=current_user.id, player_name=name
    ).first()
    if entry:
        flash("You are already following this player.", "danger")
        return redirect(url_for("stats.player_detail", name=name))

    db.session.add(Watchlist(user_id=current_user.id, player_name=name))
    try:
        db.session.commit()
    except IntegrityError:
        # Handle a simultaneous request from another tab or a double-click.
        db.session.rollback()
        flash("You are already following this player.", "danger")
    else:
        flash("Player added to your watchlist.", "success")
    return redirect(url_for("stats.player_detail", name=name))

@stats.route("/unfollow/<name>", methods=["POST"])
@login_required
def unfollow_player(name):
    entry = Watchlist.query.filter_by(
        user_id=current_user.id, player_name=name
    ).first()
    if not entry:
        flash("You are not following this player.", "danger")
        return redirect(url_for("stats.player_detail", name=name))

    db.session.delete(entry)
    db.session.commit()
    flash("Player removed from your watchlist.", "success")
    return redirect(url_for("stats.player_detail", name=name))

@stats.route("/watchlist")
@login_required
def my_watchlist():
    names = [w.player_name for w in Watchlist.query.filter_by(user_id=current_user.id).all()]

    rows = player_summary(names)
    return render_template("stats/player_list.html", rows=rows, title="My watchlist")
