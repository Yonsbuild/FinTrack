"""WSGI entry point: ``gunicorn wsgi:app`` (Render) or ``python wsgi.py`` (local)."""

from forecast_tool.web import create_app

app = create_app()

if __name__ == "__main__":
    # Local development only. Binds to localhost.
    app.run(host="127.0.0.1", port=5000, debug=False)
