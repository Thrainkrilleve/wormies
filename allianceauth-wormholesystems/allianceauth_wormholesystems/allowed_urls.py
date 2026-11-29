"""Exact callback URLs the character-token broker will accept.

WORMHOLESYSTEMS_URL stays the single sidebar target. Extra bases live in
WORMHOLESYSTEMS_ALLOWED_URLS. Both the live app and the Rust beta use
/auth/allianceauth/callback; only the host differs. A value that is not an
absolute http(s) origin is ignored, so a bad entry cannot widen the check.
"""

from urllib.parse import urlsplit

CALLBACK_PATH = "/auth/allianceauth/callback"


def normalize_base_url(value):
    """Return scheme://host[:port], or None when the value is not a bare origin."""
    if not isinstance(value, str):
        return None

    candidate = value.strip()
    if not candidate or "*" in candidate or "\\" in candidate:
        return None

    parts = urlsplit(candidate)
    if parts.scheme not in ("http", "https"):
        return None
    if parts.username or parts.password or parts.query or parts.fragment:
        return None

    host = parts.hostname
    if not host:
        return None

    path = (parts.path or "").rstrip("/")
    if path:
        return None

    netloc = f"[{host}]" if ":" in host else host
    if parts.port:
        netloc = f"{netloc}:{parts.port}"

    return f"{parts.scheme}://{netloc}"


def allowed_callback_urls(primary, extra=()):
    """Exact redirect URIs, primary first, then any additional bases."""
    values = [primary]
    if isinstance(extra, str):
        values.append(extra)
    elif extra:
        values.extend(extra)

    callbacks = []
    seen = set()
    for value in values:
        base = normalize_base_url(value)
        if base is None or base in seen:
            continue
        seen.add(base)
        callbacks.append(f"{base}{CALLBACK_PATH}")

    return callbacks


def registered_redirect_uris(application):
    raw = getattr(application, "redirect_uris", None)
    if not isinstance(raw, str):
        return []
    return [part.strip() for part in raw.split() if part.strip()]


def client_has_allowed_redirect(application, callbacks):
    """True only when a registered redirect equals one allowed callback.

    Matching is exact. A registered wildcard, prefix, or lookalike host does
    not count. When the model stores redirects only behind redirect_uri_allowed,
    that method is called with each exact callback and never with a pattern.
    """
    if not callbacks:
        return False

    registered = registered_redirect_uris(application)
    if registered:
        allowed = set(callbacks)
        return any(uri in allowed for uri in registered)

    checker = getattr(application, "redirect_uri_allowed", None)
    if not callable(checker):
        return False

    return any(checker(callback) for callback in callbacks)
