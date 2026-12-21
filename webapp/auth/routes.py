# webapp/auth/routes.py  (skeleton only)
from flask import render_template, redirect, url_for, flash, request
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from flask_login import login_user, logout_user, login_required, current_user
from . import auth
from ..extensions import db
from ..models import User
from ..queries import normalize_username, normalize_email

@auth.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        flash("You are already logged in.", "info")
        return redirect(url_for("main.index"))

    if request.method == "POST":
        username = normalize_username(request.form["username"])
        email = normalize_email(request.form["email"])
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]
        birthday = datetime.strptime(request.form["birthday"], "%Y-%m-%d").date() if request.form.get("birthday") else None

        # Validate form inputs
        if not username or not email or not password or not confirm_password:
            flash("Please fill out all required fields.", "danger")
            return redirect(url_for("auth.register"))

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("auth.register"))

        # Check if the username or email already exists
        existing_user = User.query.filter((User.username == username) | (User.email == email)).first()
        if existing_user:
            flash("Username or email already exists.", "danger")
            return redirect(url_for("auth.register"))

        # Create a new user
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, email=email, birthday=birthday, password_hash=hashed_password)
        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful! You can now log in.", "success")
        return redirect(url_for("main.index"))  # Redirect to login page after successful registration

    return render_template("auth/register.html")

# Login route
@auth.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        flash("You are already logged in.", "info")
        return redirect(url_for("main.index"))

    if request.method == "POST":
        email = normalize_email(request.form["email"])
        password = request.form["password"]

        # Find the user by email
        user = User.query.filter(User.email == email).first()

        # Check if the user exists and the password is correct
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            flash("Login successful!", "success")
            return redirect(url_for("main.index"))
        else:
            flash("Invalid email or password.", "danger")

    return render_template("auth/login.html")

@auth.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
