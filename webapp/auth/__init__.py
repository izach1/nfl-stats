# webapp/auth/__init__.py
from flask import Blueprint

auth = Blueprint("auth", __name__)

from . import routes   # bottom of the file, same as main