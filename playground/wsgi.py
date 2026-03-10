"""WSGI entry point"""

from playground.application import create_app

app = create_app()

if __name__ == "__main__":
    from playground import config

    app.run(host="0.0.0.0", port=config.WEBAPP_PORT, debug=True)
