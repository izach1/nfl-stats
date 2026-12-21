# webapp/stats/__init__.py
from flask import Blueprint

stats = Blueprint("stats", __name__)

from . import routes