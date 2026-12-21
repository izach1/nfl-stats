from flask_login import UserMixin
from .extensions import db, login_manager

def is_prime_time(weekday, gametime):
    return weekday in ("Monday", "Thursday") or (gametime or "") >= "19:00"

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    birthday = db.Column(db.Date, nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")

class Player(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    team = db.Column(db.String(50), nullable=False)
    position = db.Column(db.String(50), nullable=False)
    season = db.Column(db.Integer, nullable=False)
    passing_yards = db.Column(db.Integer, default=0)
    rushing_yards = db.Column(db.Integer, default=0)
    receiving_yards = db.Column(db.Integer, default=0)
    touchdowns = db.Column(db.Integer, default=0)
    headshot = db.Column(db.String(255))   # nflverse headshot_url, hotlinked from NFL servers

    __table_args__ = (
        db.UniqueConstraint("name", "team", "season", name="uq_player_team_season"),
    )

class Game(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    team = db.Column(db.String(50), nullable=False)
    season = db.Column(db.Integer, nullable=False)
    week = db.Column(db.Integer, nullable=False)
    opponent = db.Column(db.String(50), nullable=False)
    home = db.Column(db.Boolean, nullable=False)
    game_id = db.Column(db.String(20))
    team_score = db.Column(db.Integer)
    opp_score = db.Column(db.Integer)
    weekday = db.Column(db.String(10))
    # kickoff, Eastern time, "HH:MM"
    gametime = db.Column(db.String(5))
    # outdoors, dome, open or closed
    roof = db.Column(db.String(10))
    temp = db.Column(db.Integer)
    wind = db.Column(db.Integer)
    completions = db.Column(db.Integer, default=0)
    attempts = db.Column(db.Integer, default=0)
    carries = db.Column(db.Integer, default=0)
    receptions = db.Column(db.Integer, default=0)
    targets = db.Column(db.Integer, default=0)
    passing_yards = db.Column(db.Integer, default=0)
    rushing_yards = db.Column(db.Integer, default=0)
    receiving_yards = db.Column(db.Integer, default=0)
    touchdowns = db.Column(db.Integer, default=0)

    __table_args__ = (
        db.UniqueConstraint("name", "team", "season", "week", name="uq_game_player_week"),
    )
    
    @property
    def result(self):
        if self.team_score is None or self.opp_score is None:
            return ""
        if self.team_score > self.opp_score:
            letter = "W"
        elif self.team_score < self.opp_score:
            letter = "L"
        else:
            letter = "T"
        return f"{letter} {self.team_score}-{self.opp_score}"

    @property
    def prime_time(self):
        return is_prime_time(self.weekday, self.gametime)

    @property
    def conditions(self):
        if self.roof in ("dome", "closed"):
            return "Indoors"
        if self.temp is None:
            return "Outdoors"
        return f"{self.temp}°F, {self.wind or 0} mph wind"

class ScheduledGame(db.Model):
    game_id = db.Column(db.String(20), primary_key=True)
    season = db.Column(db.Integer, nullable=False, index=True)
    week = db.Column(db.Integer, nullable=False)
    gameday = db.Column(db.Date)
    weekday = db.Column(db.String(10))
    gametime = db.Column(db.String(5))      # kickoff, Eastern time, "HH:MM"
    away_team = db.Column(db.String(5), nullable=False)
    home_team = db.Column(db.String(5), nullable=False)
    away_score = db.Column(db.Integer)      # blank until the game is played
    home_score = db.Column(db.Integer)
    roof = db.Column(db.String(10))
    stadium = db.Column(db.String(100))
    spread_line = db.Column(db.Float)       # points the home team is favored by

    @property
    def prime_time(self):
        return is_prime_time(self.weekday, self.gametime)

    @property
    def kickoff(self):
        """'20:15' -> '8:15 PM ET'"""
        if not self.gametime:
            return ""
        h, m = map(int, self.gametime.split(":"))
        return f"{(h - 1) % 12 + 1}:{m:02d} {'PM' if h >= 12 else 'AM'} ET"

    @property
    def final(self):
        return self.home_score is not None

    @property
    def line_label(self):
        """Favorite and spread, e.g. 'DET -5.5'."""
        if self.spread_line is None:
            return ""
        if self.spread_line == 0:
            return "Even"
        favorite = self.home_team if self.spread_line > 0 else self.away_team
        return f"{favorite} -{abs(self.spread_line):g}"

    @property
    def setting(self):
        if self.roof in ("dome", "closed"):
            return "Indoors"
        if self.roof in ("outdoors", "open"):
            return "Outdoors"
        return "Retractable roof" if self.roof else ""

class Team(db.Model):
    abbr = db.Column(db.String(5), primary_key=True)   # same codes as Player.team, e.g. "LA"
    name = db.Column(db.String(50), nullable=False)
    color = db.Column(db.String(7))     # a team color that shows up on the dark player banner
    logo = db.Column(db.String(255))    # ESPN logo, hotlinked

class Watchlist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
    )
    player_name = db.Column(db.String(80), nullable=False)

    __table_args__ = (
        db.UniqueConstraint("user_id", "player_name", name="uq_user_player"),
    )

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))