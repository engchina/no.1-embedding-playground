"""API response wrapper - same pattern as reference."""

from flask import jsonify


def success(data=None, status=200):
    return jsonify({"data": data, "errorMessages": [], "warningMessages": []}), status


def error(message: str, status=400, warnings=None):
    return (
        jsonify(
            {
                "data": None,
                "errorMessages": [message] if isinstance(message, str) else message,
                "warningMessages": warnings or [],
            }
        ),
        status,
    )
