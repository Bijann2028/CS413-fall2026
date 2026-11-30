import argparse

from .app import create_app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Local in-memory studio database")
    parser.add_argument("--port", type=int, default=8009)
    args = parser.parse_args()
    create_app().run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False, threaded=True)
