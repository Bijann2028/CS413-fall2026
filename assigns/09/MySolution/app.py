"""HTTP routing and error translation; business rules live in database.py."""
import json

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from .database import Database
from .errors import ApiError, invalid
from .validation import BODY_BYTES, query


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("nonfinite JSON number")


def read_body():
    if request.mimetype != "application/json":
        raise ApiError(415, "invalid_request", "Content-Type must be application/json.")
    try:
        return json.loads(request.get_data().decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=reject_constant)
    except (ValueError, UnicodeError, RecursionError):
        invalid("Body must be valid UTF-8 JSON without duplicate keys or nonfinite numbers.")


def record_response(kind, record, status=200):
    response = jsonify({"program" if kind == "programs" else "collection": record})
    response.status_code = status
    response.headers["ETag"] = f'"{record["revision"]}"'
    if status == 201 and request.path.endswith(("/programs", "/collections")):
        response.headers["Location"] = f'/api/v1/{kind}/{record["id"]}'
    return response


def create_app(database=None):
    app = Flask(__name__, static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = BODY_BYTES
    db = database if database is not None else Database()
    app.extensions["database"] = db

    @app.before_request
    def request_rules():
        if request.path.startswith("/api/"):
            if request.content_length is not None and request.content_length > BODY_BYTES:
                raise ApiError(413, "invalid_request", "HTTP body exceeds 262144 bytes.")
            if request.method in ("GET", "HEAD", "DELETE") and request.get_data():
                invalid("This method accepts no request body.")

    @app.after_request
    def no_cache(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(ApiError)
    def api_error(error):
        return jsonify(error.body), error.status

    @app.errorhandler(HTTPException)
    def http_error(error):
        code = "record_not_found" if error.code == 404 else "invalid_request"
        if error.code >= 500:
            code = "internal_error"
        response = jsonify({"error": {"code": code, "message": error.name}})
        response.status_code = error.code
        if error.code == 405:
            response.headers["Allow"] = ", ".join(error.valid_methods or [])
        return response

    @app.errorhandler(Exception)
    def unexpected(error):
        app.logger.exception("Unexpected database failure")
        return jsonify({"error": {"code": "internal_error", "message": "Internal server error."}}), 500

    @app.get("/")
    def studio():
        return app.send_static_file("index.html")

    @app.get("/api/v1/health")
    def health():
        query(request.args, False)
        return jsonify(status="ok", version="1.0")

    def resource_list(kind):
        limit, cursor = query(request.args, request.method in ("GET", "HEAD"))
        if request.method in ("GET", "HEAD"):
            return jsonify(db.list(kind, limit, cursor))
        return record_response(kind, db.create(kind, read_body()), 201)

    def resource_record(kind, record_id):
        query(request.args, False)
        if request.method in ("GET", "HEAD"):
            return record_response(kind, db.get(kind, record_id))
        match = request.headers.get("If-Match")
        if request.method == "DELETE":
            db.delete(kind, record_id, match)
            return "", 204
        return record_response(kind, db.update(kind, record_id, read_body(), match))

    for kind in ("programs", "collections"):
        # Bind kind in the default parameter, avoiding closure late binding.
        app.add_url_rule(f"/api/v1/{kind}", f"{kind}_list",
                         lambda kind=kind: resource_list(kind), methods=["GET", "POST"])
        app.add_url_rule(f"/api/v1/{kind}/<record_id>", f"{kind}_record",
                         lambda record_id, kind=kind: resource_record(kind, record_id),
                         methods=["GET", "PUT", "DELETE"])

    def cases(collection_id, case_id=None):
        query(request.args, False)
        body = None if request.method == "DELETE" else read_body()
        record = db.mutate_case(collection_id, case_id, request.method, body,
                                request.headers.get("If-Match"))
        return record_response("collections", record, 201 if request.method == "POST" else 200)

    app.add_url_rule("/api/v1/collections/<collection_id>/cases", "case_add", cases, methods=["POST"])
    app.add_url_rule("/api/v1/collections/<collection_id>/cases/<case_id>", "case_change", cases,
                     methods=["PUT", "DELETE"])
    return app
