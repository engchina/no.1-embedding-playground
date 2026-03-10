"""Static file serving blueprint."""

from pathlib import Path

from flask import Blueprint, send_from_directory

UI_DIR = Path(__file__).resolve().parent.parent.parent.parent / "ui"

static_bp = Blueprint("static", __name__)


@static_bp.route("/")
def index():
    return send_from_directory(UI_DIR, "index.html")


@static_bp.route("/css/<path:filename>")
def css(filename):
    return send_from_directory(UI_DIR / "css", filename)


@static_bp.route("/js/<path:filename>")
def js(filename):
    return send_from_directory(UI_DIR / "js", filename)
