"""Flask application factory"""

from flask import Flask

from playground import config
from playground.app.error_handlers.handlers import register_error_handlers
from playground.app.middlewares.cors import register_cors


def create_app() -> Flask:
    app = Flask(
        __name__,
        static_folder=None,
    )
    app.config["SECRET_KEY"] = config.SECRET_KEY

    register_cors(app)
    register_error_handlers(app)

    from playground.app.blueprints.api.api_blueprint import api_bp
    from playground.app.blueprints.static.static_blueprint import static_bp

    app.register_blueprint(api_bp, url_prefix="/api/v1")
    app.register_blueprint(static_bp, url_prefix="/")

    return app
