"""WSGI entry point for a hosted deployment (PythonAnywhere, gunicorn, …).

PythonAnywhere imports this file and looks for `application`. Nothing else in
the project changes: app.py still runs its own development server when used
directly.

The two directories Flask writes to - the upload store and the session files -
are created here, because a fresh host has neither.
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

UPLOADS = os.path.join(BASE, os.getenv("UPLOAD_DIRECTORY", "uploads"))
SESSIONS = os.path.join(BASE, os.getenv("SESSION_DIRECTORY", "uploads/.sessions"))
os.makedirs(UPLOADS, exist_ok=True)
os.makedirs(SESSIONS, exist_ok=True)

from app import app as application  # noqa: E402
