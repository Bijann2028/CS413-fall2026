"""Separate launcher for the unchanged Assign07 language service, with local CORS.

This module is never imported by the database. Run it in a second process.
"""
import argparse
import importlib
from pathlib import Path
import re
import sys


def create_language_app():
    root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(root))
    try:
        factory = importlib.import_module("assigns.07.MySolution.app").create_app
    except ModuleNotFoundError as error:
        raise RuntimeError("Keep the course repository's assigns/07/MySolution and LAMBDA3 directories.") from error
    app = factory()
    from flask import request

    @app.after_request
    def local_studio_access(response):
        origin = request.headers.get("Origin", "")
        if re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):[0-9]+", origin):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        return response

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Real Assign07 LAMBDA3 service with local browser access")
    parser.add_argument("--port", type=int, default=8007)
    args = parser.parse_args()
    create_language_app().run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False, threaded=True)
