"""
KenHut OS — Production WSGI Entry Point

Usage with Gunicorn (recommended for Linux/Mac):
    pip install gunicorn
    gunicorn --bind 0.0.0.0:5000 --workers 2 --timeout 60 wsgi:app

Usage with Waitress (recommended for Windows):
    pip install waitress
    waitress-serve --host=0.0.0.0 --port=5000 wsgi:app

Usage with built-in server (development only):
    python3 run.py
"""
import os
from app.database import init_db

os.makedirs('database', exist_ok=True)
init_db()

from main import app  # noqa: E402

if __name__ == '__main__':
    app.run()
