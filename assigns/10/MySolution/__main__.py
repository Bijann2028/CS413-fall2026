"""Single-process production WSGI launcher, loopback only behind a tunnel."""
import argparse
from .app import create_app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8010)
    args = parser.parse_args()
    from waitress import serve
    app = create_app()
    print(f'LAMBDA studio serving {app.config["ORIGIN"]}', flush=True)
    serve(app, host='127.0.0.1', port=args.port, threads=6,
          max_request_body_size=262144, channel_timeout=40, ident='LAMBDA-studio')


if __name__ == '__main__':
    main()
