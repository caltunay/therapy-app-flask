"""Starts the app. The server runs `gunicorn app:app`, a developer runs `python app.py`."""
from therapy import create_app

app = create_app()

if __name__ == '__main__':
    app.run(debug=True, port=5001)
