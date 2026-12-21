from flask import render_template, redirect, url_for, flash, request
from datetime import datetime
from flask_login import login_required, current_user
from sqlalchemy import func
from ..auth.decorators import role_required
from . import main
from ..extensions import db
from ..models import User, Player, Watchlist
from ..queries import normalize_email, player_summary, normalize_username, current_season, week_scoreboard


@main.route('/')
@login_required
def index():
    names = [
        w.player_name
        for w in Watchlist.query.filter_by(user_id=current_user.id).all()
    ]
    season = current_season()
    if not Player.query.filter_by(season=season).first():
        # current season isn't imported yet: use the newest one we have
        season = db.session.query(func.max(Player.season)).scalar()

    rows = player_summary(names, season=season)
    week, games, teams = week_scoreboard(season)
    return render_template('home.html', rows=rows, season=season, week=week, games=games, teams=teams)

@main.route('/users')
@role_required("admin")
def list_users():
    users = User.query.all()
    return render_template('users.html', users=users)

# READ - View an individual user
@main.route('/view/<int:user_id>', methods=['GET'])
@role_required("admin")
def view_user(user_id):
    user = User.query.get_or_404(user_id) 
    return render_template('view_user.html', user=user)

# UPDATE - Edit an individual user
@main.route('/update/<int:user_id>', methods=['POST'])
@role_required("admin")
def update_user(user_id):
    user = User.query.get_or_404(user_id)

    username = normalize_username(request.form['username'])
    email = normalize_email(request.form['email'])

    duplicate = User.query.filter(
        ((User.username == username) | (User.email == email)) & (User.id != user_id)
    ).first()
    if duplicate:
        flash("Username or email already in use.", "danger")
        return redirect(url_for('main.view_user', user_id=user_id))

    birthday_str = request.form.get('birthday', '').strip()
    if birthday_str:
        try:
            birthday = datetime.strptime(birthday_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid birthday format. Use the date picker.", "danger")
            return redirect(url_for('main.view_user', user_id=user_id))
    else:
        birthday = None

    user.username = username
    user.email = email
    user.birthday = birthday
    db.session.commit()
    flash('User updated successfully!', 'success')

    return redirect(url_for('main.view_user', user_id=user_id))

# DELETE - Delete a user
@main.route('/delete/<int:user_id>', methods=['POST'])
@role_required("admin")
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    flash('User deleted.', 'success')
    return redirect(url_for('main.list_users'))