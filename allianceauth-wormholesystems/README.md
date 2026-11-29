# Wormhole Systems for Alliance Auth

This app integrates [Wormhole Systems](https://wormhole.systems) into **Alliance Auth**:
- Adds a **Wormhole Systems** item directly in the Alliance Auth sidebar navigation.
- Provides 1-click **Single Sign-On (SSO)** via the Alliance Auth OIDC Provider.
- Enables permission gating so only pilots with `wormholesystems.access_wormholesystems` can see and access the mapper.

---

## Installation into Alliance Auth

### 1. Install the Package
Add to your `conf/requirements.txt`:

```text
git+https://github.com/Thrainkrilleve/wormies.git@v0.0.21
```

Move the `@vX.Y.Z` pin when a new tag is published. The steps are in `docs/RELEASING.md`.

Or install via pip inside your Alliance Auth environment:

```bash
pip install git+https://github.com/Thrainkrilleve/wormies.git@v0.0.21
```

### 2. Configure `local.py`
In your Alliance Auth `local.py` (e.g. `conf/local.py`):

```python
# Add to INSTALLED_APPS:
INSTALLED_APPS += [
    'allianceauth_wormholesystems',
]

# Sidebar target. This stays a single URL.
WORMHOLESYSTEMS_URL = "https://wormhole.example.com"

# Optional extra origins that may call the character-token broker.
# Each entry is a bare https origin. The callback path is added by the plugin.
# The Rust beta uses the same path as the live app: /auth/allianceauth/callback.
WORMHOLESYSTEMS_ALLOWED_URLS = [
    "https://beta.example.com",
]

# Serve Wormhole Systems claims from this plugin's validator:
OAUTH2_PROVIDER["OAUTH2_VALIDATOR_CLASS"] = (
    "allianceauth_wormholesystems.auth_provider.WormholeSystemsOAuth2Validator"
)
```

### 3. Run Migrations
Run migrations to register the app permissions:

```bash
python manage.py migrate
```

### 4. Create the OIDC Application in Alliance Auth Admin
Go to Alliance Auth Admin (`https://auth.example.com/admin/`):
1. Navigate to **AllianceAuth OIDC** > **Applications** > **Add Application**.
2. Fill in the fields:
   - **Name:** `Wormhole Systems`
   - **Client Type:** `Confidential`
   - **Authorization Grant Type:** `Authorization code`
   - **Redirect URIs:** one exact URI per install, for example
     `https://wormhole.example.com/auth/allianceauth/callback` and
     `https://beta.example.com/auth/allianceauth/callback`
   - **Algorithm:** `RS256`
   - **Skip Authorization:** `True`
3. Copy the generated **Client ID** and **Client Secret** and add them to your Alliance Auth `.env`:
   - `WS_CLIENT_ID`
   - `WS_CLIENT_SECRET`

Wormhole Systems refreshes copied ESI access tokens by calling `POST /wormholesystems/api/character-token/` with that same client id and secret (HTTP Basic) and a JSON body `{"character_id": 123}`. Alliance Auth refreshes the token with its own EVE application and returns a current access token. The refresh token is not returned.

The broker accepts the client only when the secret matches and one of the application's registered redirect URIs is exactly `{origin}/auth/allianceauth/callback` for `WORMHOLESYSTEMS_URL` or an entry in `WORMHOLESYSTEMS_ALLOWED_URLS`. The match is the full URI. A wildcard, a different host, or an extra path does not pass. Leave `WORMHOLESYSTEMS_ALLOWED_URLS` unset to keep the previous single-URL check. The sidebar still opens `WORMHOLESYSTEMS_URL` only. Register both callback URIs on the OAuth application (or use one application per origin, each with its own exact redirect). Do not put `*` in either setting.

Alliance Auth wraps plugin URLs in a login and main-character check. This route is excluded (`allianceauth_wormholesystems.views.character_token`), and the plugin adds the URL app name `wormholesystems` to `APPS_WITH_PUBLIC_VIEWS`, which is the list Alliance Auth consults before it honors that exclusion. HTTP Basic remains the only gate: POST only, CSRF-exempt, constant-time secret compare. Keep the route last in the plugin's `urls.py`. Alliance Auth stops decorating at the first excluded view, so a pattern after it would skip the login gate too. An existing install needs a package version that contains this exclusion, then a redeploy. Until then Wormhole Systems keeps the copied token and asks the pilot to sign in with EVE directly.

## OIDC claims

Claims are included only when the token's scopes allow them. `sub` stays on `openid`. Everything below is on `profile`, which is what Wormhole Systems already requests.

| Claim | Value |
| --- | --- |
| `character_id`, `character_name` | Main character. |
| `characters` | Every character with an ESI token, including alts. Each entry has `character_id`, `character_name`, `character_owner_hash`, `scopes`, `corporation_id`, `corporation_name`, `corporation_ticker`, `alliance_id`, `alliance_name`, and `alliance_ticker`. Alliance fields are `null` when the character has no alliance. |
| `permissions` | `["wormholesystems.access_wormholesystems"]` when the user has that permission, otherwise `[]`. |
| `state` | The Alliance Auth state name. |
| `groups` | Alliance Auth group names only. This replaces the provider's `groups` claim, which appends the state name. |
| `aa_groups` | The same group-name list. Use this if a provider build appends the state after plugin claims. |
| `eve_corporation_id`, `eve_corporation_name`, `eve_corporation_ticker` | Main character's corporation. |
| `eve_alliance_id`, `eve_alliance_name`, `eve_alliance_ticker` | Main character's alliance, or `null`. |
| `discord` | Linked Discord account, when one exists. |

`characters` does **not** include `access_token` or `refresh_token`. Wormhole Systems asks `POST /wormholesystems/api/character-token/` for a current access token at login and again when a stored token needs refreshing. An older Wormhole Systems build that still finds both tokens on a character entry will keep using them.

### Beta environment

The Rust beta reads these claims when it logs in through Alliance Auth. Point it at this auth host (example only):

```text
AA_ISSUER=https://auth.example.com
AA_GROUPS_CLAIM=groups
AA_STATE_CLAIM=state
```

`groups` is group names only when `OAUTH2_VALIDATOR_CLASS` is this plugin. If the installed `allianceauth-oidc-provider` still appends the state onto `groups`, set `AA_GROUPS_CLAIM=aa_groups` instead. `permissions` is the list checked for `wormholesystems.access_wormholesystems`. Corporation and alliance ids, names, and tickers are the `eve_*` claims above, and the same fields on each `characters` entry.

These claims shipped in package version `0.1.4`. Multiple broker origins are package version `0.1.5`. Pin `git+https://github.com/Thrainkrilleve/wormies.git@v0.1.5` after that tag is pushed. Until then the install pin above stays on the last published tag.

### 5. Grant Permissions to Users / Groups
In Alliance Auth Admin:
- Go to **Authentication and Authorization** > **Groups** (or **States**).
- Grant the permission `wormholesystems | General | Can access Wormhole Systems` to the appropriate groups or member states (e.g. `Member`, `Wormhole Division`).
- Pilots with this permission will see the "Wormhole Systems" link in their sidebar.
