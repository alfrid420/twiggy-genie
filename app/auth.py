"""Bearer tokens for Twiggy Genie.

POST /api/eval/token creates a fresh user + profile and returns a token.
From then on, identity comes ONLY from that token (Authorization: Bearer
...). A user_id sent in a request body or tool argument is never trusted,
so one eval user can never act as another.
"""

import contextvars
import secrets
import uuid

# Set by the auth middleware for each request; MCP tools read it.
current_user_id = contextvars.ContextVar("current_user_id", default=None)


class TokenStore:
    """In-memory token -> user_id map (a database can replace this later)."""

    def __init__(self):
        self._tokens = {}

    def issue(self):
        """Create a new user id + token pair."""
        user_id = f"eval-{uuid.uuid4().hex[:12]}"
        token = secrets.token_urlsafe(32)
        self._tokens[token] = user_id
        return user_id, token

    def verify(self, token):
        """Return the user_id for a token, or None if missing/bad."""
        if not token:
            return None
        return self._tokens.get(token)


def bearer_token(authorization_header):
    """Extract the token from 'Authorization: Bearer <token>', else None."""
    if not authorization_header:
        return None
    parts = authorization_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        return None
    return parts[1].strip()
