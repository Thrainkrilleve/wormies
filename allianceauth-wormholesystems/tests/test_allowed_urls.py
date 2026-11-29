"""The character-token broker accepts only exact callbacks for configured origins."""

import sys
import unittest
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))

from allianceauth_wormholesystems.allowed_urls import (  # noqa: E402
    allowed_callback_urls,
    client_has_allowed_redirect,
)


LIVE = "https://wormhole.example.com"
BETA = "https://beta.example.com"
LIVE_CALLBACK = f"{LIVE}/auth/allianceauth/callback"
BETA_CALLBACK = f"{BETA}/auth/allianceauth/callback"


class _Application:
    def __init__(self, redirect_uris):
        self.redirect_uris = redirect_uris


class AllowedUrlTests(unittest.TestCase):
    def test_primary_url_alone_keeps_the_single_callback(self):
        self.assertEqual(allowed_callback_urls(LIVE, []), [LIVE_CALLBACK])

    def test_extra_origin_adds_the_beta_callback(self):
        self.assertEqual(
            allowed_callback_urls(LIVE, [BETA]),
            [LIVE_CALLBACK, BETA_CALLBACK],
        )

    def test_a_single_extra_string_is_one_origin(self):
        self.assertEqual(
            allowed_callback_urls(LIVE, BETA),
            [LIVE_CALLBACK, BETA_CALLBACK],
        )

    def test_invalid_entries_are_dropped(self):
        callbacks = allowed_callback_urls(
            LIVE,
            [
                "https://*.example.com",
                "https://user:secret@beta.example.com",
                "https://beta.example.com/auth/allianceauth/callback",
                "javascript:alert(1)",
                "https://beta.example.com/extra",
                BETA,
            ],
        )
        self.assertEqual(callbacks, [LIVE_CALLBACK, BETA_CALLBACK])

    def test_exact_registered_redirect_matches_either_origin(self):
        callbacks = [LIVE_CALLBACK, BETA_CALLBACK]
        self.assertTrue(client_has_allowed_redirect(_Application(LIVE_CALLBACK), callbacks))
        self.assertTrue(
            client_has_allowed_redirect(
                _Application(f"{LIVE_CALLBACK}\n{BETA_CALLBACK}"),
                [BETA_CALLBACK],
            )
        )

    def test_lookalikes_and_wildcards_do_not_match(self):
        callbacks = [LIVE_CALLBACK]
        rejects = [
            "https://wormhole.example.com.evil.example/auth/allianceauth/callback",
            "https://wormhole.example.com/*",
            "https://wormhole.example.com/auth/allianceauth/callback/extra",
            "https://evil.example.com/auth/allianceauth/callback",
            LIVE_CALLBACK + "?next=https://evil.example.com",
        ]
        for redirect_uris in rejects:
            self.assertFalse(
                client_has_allowed_redirect(_Application(redirect_uris), callbacks),
                redirect_uris,
            )

    def test_a_longer_registered_uri_does_not_match_as_a_substring(self):
        registered = LIVE_CALLBACK + ".evil"
        self.assertIn(LIVE_CALLBACK, registered)
        self.assertFalse(
            client_has_allowed_redirect(_Application(registered), [LIVE_CALLBACK])
        )


if __name__ == "__main__":
    unittest.main()
