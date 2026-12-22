"""Bearer tokens for Twiggy Genie.

POST /api/eval/token creates a fresh user + profile and returns a token.
From then on, identity comes ONLY from that token (Authorization: Bearer
...). A user_id sent in a request body or tool argument is never trusted,
so one eval user can never act as another.
"""

import contextvars
import threading
import secrets
import uuid

# Set by the auth middleware for each request; MCP tools read it.
current_user_id = contextvars.ContextVar("current_user_id", default=None)


class TokenStore:
    """In-memory token -> user_id map (a database can replace this later)."""

    def __init__(self):
        self._tokens = {}
        self._lock = threading.Lock()

    def issue(self):
        """Create a new user id + token pair."""
        user_id = f"eval-{uuid.uuid4().hex[:12]}"
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._tokens[token] = user_id
        return user_id, token

    def revoke(self, token):
        """Forget a token (e.g. profile validation failed after issue)."""
        with self._lock:
            self._tokens.pop(token, None)

    def verify(self, token):
        """Return the user_id for a token, or None if missing/bad."""
        if not token:
            return None
        with self._lock:
            return self._tokens.get(token)


def bearer_token(authorization_header):
    """Extract the token from 'Authorization: Bearer <token>', else None."""
    if not authorization_header:
        return None
    parts = authorization_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        return None
    token = parts[1].strip()
    return token if token and not any(ch.isspace() for ch in token) else None
