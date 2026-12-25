# CSRF protection and safe redirects
import hmac
import secrets
from urllib.parse import urlparse

from flask import abort, current_app, request, session


def csrf_token():
    if '_csrf' not in session:
        session['_csrf'] = secrets.token_urlsafe(32)
    return session['_csrf']


def check_csrf():
    if current_app.testing or request.method != 'POST':
        return
    if request.path.startswith('/api/'):
        return  # the API uses its own key
    sent = request.form.get('csrf_token', '')
    saved = session.get('_csrf', '')
    if not saved or not hmac.compare_digest(sent.encode(), saved.encode()):
        abort(400, description='Your form expired. Go back, refresh the page and try again.')


def is_safe_next(target):
    if not target or not target.startswith('/') or target.startswith('//'):
        return False
    if '\\' in target or any(ord(c) < 32 for c in target):
        return False
    parts = urlparse(target)
    return not parts.scheme and not parts.netloc
