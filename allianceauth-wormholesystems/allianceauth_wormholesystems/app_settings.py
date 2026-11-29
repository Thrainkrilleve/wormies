from django.conf import settings

# Base URL of the Wormhole Systems deployment. The sidebar always uses this.
WORMHOLESYSTEMS_URL = getattr(
    settings,
    "WORMHOLESYSTEMS_URL",
)

# Extra origins whose /auth/allianceauth/callback may call the character-token
# broker, for example the Rust beta. A list of absolute origins. Empty by default.
WORMHOLESYSTEMS_ALLOWED_URLS = getattr(
    settings,
    "WORMHOLESYSTEMS_ALLOWED_URLS",
    [],
)

# Icon class for the sidebar menu item (FontAwesome)
WORMHOLESYSTEMS_MENU_ICON = getattr(
    settings,
    "WORMHOLESYSTEMS_MENU_ICON",
    "fas fa-compass",
)

# Text displayed in the sidebar menu item
WORMHOLESYSTEMS_MENU_TEXT = getattr(
    settings,
    "WORMHOLESYSTEMS_MENU_TEXT",
    "Wormhole Systems",
)

# Order in the sidebar menu (default 1050 for community apps)
WORMHOLESYSTEMS_MENU_ORDER = getattr(
    settings,
    "WORMHOLESYSTEMS_MENU_ORDER",
    1050,
)
