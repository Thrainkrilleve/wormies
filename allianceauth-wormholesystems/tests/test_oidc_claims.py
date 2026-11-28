"""OIDC claims added for Wormhole Systems must not carry ESI tokens."""

import importlib
import sys
import types
import unittest
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))


def _stub_esi() -> None:
    if "esi.decorators" in sys.modules:
        return

    esi = types.ModuleType("esi")
    decorators = types.ModuleType("esi.decorators")

    def token_required(*_args, **_kwargs):
        def decorate(view):
            return view

        return decorate

    decorators.token_required = token_required
    esi.decorators = decorators
    sys.modules["esi"] = esi
    sys.modules["esi.decorators"] = decorators


def _stub_provider() -> None:
    package = types.ModuleType("allianceauth_oidc")
    provider = types.ModuleType("allianceauth_oidc.auth_provider")

    class AllianceAuthOAuth2Validator:
        oidc_claim_scope = {
            "sub": "openid",
            "name": "profile",
            "groups": "profile",
        }

        def get_additional_claims(self):
            # The stock provider appends the state name onto groups.
            return {
                "groups": lambda request: ["Wormhole Ops", request.user.profile.state.name],
            }

    provider.AllianceAuthOAuth2Validator = AllianceAuthOAuth2Validator
    sys.modules["allianceauth_oidc"] = package
    sys.modules["allianceauth_oidc.auth_provider"] = provider


def _install_characters() -> None:
    eveonline = types.ModuleType("allianceauth.eveonline")
    models = types.ModuleType("allianceauth.eveonline.models")

    class Character:
        def __init__(self, character_id, corporation_id, corporation_name, corporation_ticker, alliance_id, alliance_name, alliance_ticker):
            self.character_id = character_id
            self.character_name = "Main" if character_id == 100 else "Alt"
            self.corporation_id = corporation_id
            self.corporation_name = corporation_name
            self.corporation_ticker = corporation_ticker
            self.alliance_id = alliance_id
            self.alliance_name = alliance_name
            self.alliance_ticker = alliance_ticker

    roster = {
        100: Character(100, 98000001, "Example Corp", "EXC", 99000001, "Example Alliance", "EXA"),
        200: Character(200, 98000002, "Alt Corp", "ALT", None, None, None),
    }

    class Manager:
        def filter(self, character_id):
            found = roster.get(character_id)

            class Query:
                def first(self):
                    return found

            return Query()

    Character.objects = Manager()
    models.EveCharacter = Character
    sys.modules["allianceauth.eveonline"] = eveonline
    sys.modules["allianceauth.eveonline.models"] = models


class _Scopes:
    def __init__(self, names):
        self._names = names

    def values_list(self, _name, flat=False):
        return list(self._names)


class _Token:
    def __init__(self, character_id, name, owner_hash, scopes):
        self.character_id = character_id
        self.character_name = name
        self.character_owner_hash = owner_hash
        self.access_token = "secret-access-token"
        self.refresh_token = "secret-refresh-token"
        self.scopes = _Scopes(scopes)


class _TokenSet:
    def prefetch_related(self, *_args):
        return self

    def order_by(self, *_args):
        return [
            _Token(100, "Main", "hash-main", ["publicData", "esi-location.read_online.v1", "unrelated.scope"]),
            _Token(200, "Alt", "hash-alt", ["publicData"]),
        ]


class _Groups:
    def values_list(self, _name, flat=False):
        return ["Wormhole Ops"]


class _User:
    def __init__(self, allowed=True):
        self.is_authenticated = True
        self.token_set = _TokenSet()
        self.groups = _Groups()
        self.profile = types.SimpleNamespace(
            state=types.SimpleNamespace(name="Member"),
            main_character=types.SimpleNamespace(
                character_id=100,
                character_name="Main",
                corporation_id=98000001,
                corporation_name="Example Corp",
                corporation_ticker="EXC",
                alliance_id=99000001,
                alliance_name="Example Alliance",
                alliance_ticker="EXA",
            ),
        )
        self._allowed = allowed

    def has_perm(self, perm):
        return self._allowed and perm == "wormholesystems.access_wormholesystems"


class _Request:
    def __init__(self, user):
        self.user = user


class OidcClaimTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        _stub_esi()
        _stub_provider()
        _install_characters()
        sys.modules.pop("allianceauth_wormholesystems.auth_provider", None)
        cls.provider = importlib.import_module("allianceauth_wormholesystems.auth_provider")

    def _claims(self, user):
        validator = self.provider.WormholeSystemsOAuth2Validator()
        raw = validator.get_additional_claims()
        request = _Request(user)
        return {name: value(request) if callable(value) else value for name, value in raw.items()}

    def test_claim_scopes_stay_on_profile(self):
        scopes = self.provider.WormholeSystemsOAuth2Validator.oidc_claim_scope
        for claim in (
            "characters",
            "permissions",
            "state",
            "groups",
            "aa_groups",
            "eve_corporation_id",
            "eve_corporation_name",
            "eve_corporation_ticker",
            "eve_alliance_id",
            "eve_alliance_name",
            "eve_alliance_ticker",
        ):
            self.assertEqual(scopes[claim], "profile", claim)
        self.assertEqual(scopes["sub"], "openid")

    def test_characters_have_affiliations_and_no_tokens(self):
        claims = self._claims(_User())
        characters = {row["character_id"]: row for row in claims["characters"]}

        self.assertEqual(set(characters), {100, 200})
        for row in characters.values():
            self.assertNotIn("access_token", row)
            self.assertNotIn("refresh_token", row)
            blob = repr(row)
            self.assertNotIn("secret-access-token", blob)
            self.assertNotIn("secret-refresh-token", blob)

        main = characters[100]
        self.assertEqual(main["corporation_id"], 98000001)
        self.assertEqual(main["corporation_name"], "Example Corp")
        self.assertEqual(main["corporation_ticker"], "EXC")
        self.assertEqual(main["alliance_id"], 99000001)
        self.assertEqual(main["alliance_name"], "Example Alliance")
        self.assertEqual(main["alliance_ticker"], "EXA")
        self.assertEqual(main["scopes"], ["publicData", "esi-location.read_online.v1", "unrelated.scope"])

        alt = characters[200]
        self.assertEqual(alt["corporation_id"], 98000002)
        self.assertEqual(alt["corporation_name"], "Alt Corp")
        self.assertEqual(alt["corporation_ticker"], "ALT")
        self.assertIsNone(alt["alliance_id"])
        self.assertIsNone(alt["alliance_name"])
        self.assertIsNone(alt["alliance_ticker"])

    def test_permissions_state_groups_and_main_affiliation(self):
        claims = self._claims(_User())

        self.assertEqual(claims["permissions"], ["wormholesystems.access_wormholesystems"])
        self.assertEqual(claims["state"], "Member")
        self.assertEqual(claims["groups"], ["Wormhole Ops"])
        self.assertEqual(claims["aa_groups"], ["Wormhole Ops"])
        self.assertNotIn("Member", claims["groups"])
        self.assertEqual(claims["eve_corporation_id"], 98000001)
        self.assertEqual(claims["eve_corporation_name"], "Example Corp")
        self.assertEqual(claims["eve_corporation_ticker"], "EXC")
        self.assertEqual(claims["eve_alliance_id"], 99000001)
        self.assertEqual(claims["eve_alliance_name"], "Example Alliance")
        self.assertEqual(claims["eve_alliance_ticker"], "EXA")

    def test_permissions_are_empty_without_the_access_permission(self):
        claims = self._claims(_User(allowed=False))
        self.assertEqual(claims["permissions"], [])


if __name__ == "__main__":
    unittest.main()
