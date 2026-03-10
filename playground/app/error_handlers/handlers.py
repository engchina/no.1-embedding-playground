"""Global error handlers."""

import logging

from flask import Flask, jsonify

logger = logging.getLogger(__name__)


def register_error_handlers(app: Flask):
    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({"data": None, "errorMessages": [str(e)]}), 400

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"data": None, "errorMessages": ["Not found"]}), 404

    @app.errorhandler(500)
    def internal_error(e):
        logger.exception("Internal server error")
        return jsonify({"data": None, "errorMessages": ["Internal server error"]}), 500
