# webapp/__init__.py
from flask import Flask
from config import Config
from .extensions import db, login_manager

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    app.add_template_filter(lambda n: f"{int(n or 0):,}", "num")

    from . import models          # registers User with SQLAlchemy
    
    with app.app_context():
        db.create_all()

    
    from .main import main as main_bp
    app.register_blueprint(main_bp)

    from .auth import auth as auth_bp
    app.register_blueprint(auth_bp)

    from .stats import stats as stats_bp
    app.register_blueprint(stats_bp, url_prefix="/stats")

    return app