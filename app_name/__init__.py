"""Application factory for the Student Expense Tracker."""
from flask import Flask

from .routes import api
from .services import store


def create_app():
    # Flask looks for app_name/templates automatically because this
    # package is the app's root path.
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024  # reject request bodies over 16 KB
    
    app.register_blueprint(api)
    store.seed_data()  # load test records so the app can be tried immediately

    return app