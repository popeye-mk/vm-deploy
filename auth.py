"""Single shared-token gate for the web UI + API (spec section 12)."""
from functools import wraps

from flask import request, jsonify, Response

from config import AUTH_TOKEN


def _provided_token():
    return (request.headers.get("X-Auth-Token")
            or request.args.get("token")
            or request.form.get("token", ""))


def require_auth(fn):
    """Decorator: enforce AUTH_TOKEN if one is configured. No-op if unset."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if AUTH_TOKEN and _provided_token() != AUTH_TOKEN:
            wants_json = request.path.startswith("/api/")
            if wants_json:
                return jsonify({"error": "unauthorized"}), 401
            return Response("Unauthorized", 401)
        return fn(*args, **kwargs)
    return wrapper
