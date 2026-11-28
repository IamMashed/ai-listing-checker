from flask import Flask

from config import Config


def create_app(config_class: type = Config) -> Flask:
    # static_folder=None: the built frontend is served by the web blueprint.
    app = Flask(__name__, static_folder=None)
    app.config.from_object(config_class)

    from app import db

    db.init_app(app)

    from app.api import bp as api_bp

    app.register_blueprint(api_bp, url_prefix="/api")

    from app.web import bp as web_bp

    app.register_blueprint(web_bp)

    return app
