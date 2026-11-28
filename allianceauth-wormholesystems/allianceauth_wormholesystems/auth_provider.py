from allianceauth_oidc.auth_provider import AllianceAuthOAuth2Validator

from .views import WORMHOLESYSTEMS_SCOPES

_WANTED_SCOPES = set(WORMHOLESYSTEMS_SCOPES)
_ACCESS_PERMISSION = "wormholesystems.access_wormholesystems"

_AFFILIATION_FIELDS = (
    "corporation_id",
    "corporation_name",
    "corporation_ticker",
    "alliance_id",
    "alliance_name",
    "alliance_ticker",
)


def _blank_affiliation():
    return {field: None for field in _AFFILIATION_FIELDS}


def _affiliation_from(character):
    """Corp and alliance fields. Alliance values are null when the character has none."""
    if character is None:
        return _blank_affiliation()

    alliance_id = getattr(character, "alliance_id", None) or None
    return {
        "corporation_id": getattr(character, "corporation_id", None) or None,
        "corporation_name": getattr(character, "corporation_name", None) or None,
        "corporation_ticker": getattr(character, "corporation_ticker", None) or None,
        "alliance_id": alliance_id,
        "alliance_name": getattr(character, "alliance_name", None) if alliance_id else None,
        "alliance_ticker": getattr(character, "alliance_ticker", None) if alliance_id else None,
    }


def _eve_character(character_id):
    try:
        from allianceauth.eveonline.models import EveCharacter
    except Exception:
        return None

    try:
        return EveCharacter.objects.filter(character_id=character_id).first()
    except Exception:
        return None


def _authenticated_user(request):
    user = getattr(request, "user", None)
    if not user or not getattr(user, "is_authenticated", False):
        return None
    return user


class WormholeSystemsOAuth2Validator(AllianceAuthOAuth2Validator):
    oidc_claim_scope = dict(AllianceAuthOAuth2Validator.oidc_claim_scope)
    oidc_claim_scope.update({
        "character_id": "profile",
        "character_name": "profile",
        "characters": "profile",
        "discord": "profile",
        "permissions": "profile",
        "state": "profile",
        "groups": "profile",
        "aa_groups": "profile",
        "eve_corporation_id": "profile",
        "eve_corporation_name": "profile",
        "eve_corporation_ticker": "profile",
        "eve_alliance_id": "profile",
        "eve_alliance_name": "profile",
        "eve_alliance_ticker": "profile",
    })

    def get_additional_claims(self, request=None):
        parent = super().get_additional_claims
        try:
            claims = parent(request)
        except TypeError:
            claims = parent()

        def get_main_character(request):
            profile = getattr(getattr(request, "user", None), "profile", None)
            return getattr(profile, "main_character", None)

        def get_main_character_id(request):
            char = get_main_character(request)
            return char.character_id if char else None

        def get_main_character_name(request):
            char = get_main_character(request)
            return char.character_name if char else None

        def get_main_affiliation_field(field):
            def read(request):
                return _affiliation_from(get_main_character(request))[field]

            return read

        def get_characters(request):
            user = _authenticated_user(request)
            if user is None:
                return []
            chars_by_id = {}
            relevance_by_id = {}
            for token in user.token_set.prefetch_related("scopes").order_by("-created"):
                cid = token.character_id
                scopes = list(token.scopes.values_list("name", flat=True))
                # Alliance Auth keeps a separate Token row per distinct scope
                # combination any app has ever requested for this character, so a
                # character can have many tokens (one per app). Rank by how much
                # of our scope list a token covers rather than its total scope
                # count, otherwise an unrelated app's larger token wins.
                relevance = len(_WANTED_SCOPES.intersection(scopes))
                if cid not in chars_by_id or (
                    relevance,
                    len(scopes),
                ) > (
                    relevance_by_id[cid],
                    len(chars_by_id[cid]["scopes"]),
                ):
                    chars_by_id[cid] = {
                        "character_id": token.character_id,
                        "character_name": token.character_name,
                        "character_owner_hash": token.character_owner_hash,
                        "scopes": scopes,
                        **_affiliation_from(_eve_character(cid)),
                    }
                    relevance_by_id[cid] = relevance
            return list(chars_by_id.values())

        def get_permissions(request):
            user = _authenticated_user(request)
            if user is not None and user.has_perm(_ACCESS_PERMISSION):
                return [_ACCESS_PERMISSION]
            return []

        def get_state(request):
            user = _authenticated_user(request)
            profile = getattr(user, "profile", None) if user is not None else None
            state = getattr(profile, "state", None)
            name = getattr(state, "name", None)
            return name or None

        def get_group_names(request):
            """Alliance Auth group names only. The state name is the `state` claim."""
            user = _authenticated_user(request)
            groups = getattr(user, "groups", None) if user is not None else None
            if groups is None:
                return []
            return list(groups.values_list("name", flat=True))

        def get_discord_account(request):
            user = _authenticated_user(request)
            if user is None:
                return None

            # 1. Try built-in Alliance Auth Discord service module
            try:
                from allianceauth.services.modules.discord.models import DiscordUser
                du = DiscordUser.objects.filter(user=user).first()
                if du and getattr(du, "uid", None):
                    return {
                        "id": str(du.uid),
                        "username": getattr(du, "username", "") or str(du.uid),
                        "display_name": getattr(du, "nickname", None) or getattr(du, "username", None),
                        "avatar": getattr(du, "avatar", None),
                    }
            except Exception:
                pass

            # 2. Try community aadiscordbot
            try:
                from aadiscordbot.models import DiscordUser as AADiscordUser
                adu = AADiscordUser.objects.filter(user=user).first()
                if adu and getattr(adu, "uid", None):
                    return {
                        "id": str(adu.uid),
                        "username": getattr(adu, "username", "") or str(adu.uid),
                        "display_name": getattr(adu, "nickname", None) or getattr(adu, "username", None),
                        "avatar": getattr(adu, "avatar", None),
                    }
            except Exception:
                pass

            return None

        claims["character_id"] = get_main_character_id
        claims["character_name"] = get_main_character_name
        claims["characters"] = get_characters
        claims["discord"] = get_discord_account
        claims["permissions"] = get_permissions
        claims["state"] = get_state
        # Replace the provider's groups claim, which appends the state name.
        claims["groups"] = get_group_names
        claims["aa_groups"] = get_group_names
        for field in _AFFILIATION_FIELDS:
            claims[f"eve_{field}"] = get_main_affiliation_field(field)
        return claims
