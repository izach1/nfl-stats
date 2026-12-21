from flask import Blueprint

main = Blueprint('main', __name__)

from . import routes # at the bottom on purpose, avoids a circular import