# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.6] - 2026-12-01

### Added

- `php artisan wormies:export-beta <path>` writes one bundle with every user, their characters and Discord links, and every map (the same export a manager can download, plus its owner and Discord server access). The Rust beta reads it with `wormholesystems import-live`, so nobody signs in again or runs `/link` again after the move. The bundle names real accounts: keep it out of git. ([#28](https://github.com/Thrainkrilleve/wormies/pull/28))

## [0.1.5] - 2026-11-29

### Added

- The Alliance Auth character-token broker can serve more than one app. `WORMHOLESYSTEMS_ALLOWED_URLS` lists extra origins, and each one allows only its exact `/auth/allianceauth/callback` address. `WORMHOLESYSTEMS_URL` stays the sidebar link. ([#27](https://github.com/Thrainkrilleve/wormies/pull/27))

### Security

- Symfony HTTP, mailer and routing patches for the advisories reported on 2026-11-25. ([#26](https://github.com/Thrainkrilleve/wormies/pull/26))

## [0.1.4] - 2026-11-28

### Added

- The Alliance Auth plugin adds the user's Wormhole Systems permission, state, group names, and corporation and alliance details to the sign-in claims. ([#25](https://github.com/Thrainkrilleve/wormies/pull/25))

### Security

- Alliance Auth sign-in claims no longer carry ESI tokens. Wormhole Systems asks the character-token broker for them instead. An older plugin that still sends tokens keeps working. ([#25](https://github.com/Thrainkrilleve/wormies/pull/25))

## [0.1.3] - 2026-11-26

### Added

- **Draw unmapped holes** (Mapping settings, off by default) shows a dashed placeholder for each wormhole signature that has not been jumped yet. Copying its bookmark claims the next chain alias, deleting the signature removes it, and jumping the hole turns it into the real system. ([#24](https://github.com/Thrainkrilleve/wormies/pull/24))
- This changelog. ([#22](https://github.com/Thrainkrilleve/wormies/pull/22))

### Fixed

- The "Limited map access" badge shows only on a private map with an allow list that does not cover the active character. Public maps and Discord grants no longer show it. ([#23](https://github.com/Thrainkrilleve/wormies/pull/23))

## [0.1.2] - 2026-11-22

### Added

- Scheduled import of Thera and Turnur connections from EVE-Scout, every 30 minutes. It is off by default and is turned on per map in General settings. Only holes within five jumps of the map's home system or a pinned system are added unless a manager chooses another limit. Holes this import creates are updated and removed with EVE-Scout. Holes added by hand are left alone. ([#21](https://github.com/Thrainkrilleve/wormies/pull/21))

### Changed

- The Alliance Auth plugin reports its version from the git tag it was installed from. ([#18](https://github.com/Thrainkrilleve/wormies/pull/18))

### Fixed

- The live map stays connected. Allowed websocket origins are matched by host, so an address written with `https://` no longer closes the socket as "Origin not allowed". ([#19](https://github.com/Thrainkrilleve/wormies/pull/19))
- Alliance Auth can refresh a copied EVE token again. The character-token route skips the login page, and a redirect or a non-JSON reply is treated as a failure. ([#20](https://github.com/Thrainkrilleve/wormies/pull/20))

## [0.1.1] - 2026-11-22

### Security

- GitHub Actions workflows ask only for read access to repository contents. ([#17](https://github.com/Thrainkrilleve/wormies/pull/17))

## [0.1.0] - 2026-11-22

First tagged release of this fork. Everything before this tag, from the original map through Alliance Auth sign-in, Discord access, and the self-hosted image, is summarized here instead of listed commit by commit.

### Added

- Shared wormhole maps, with signatures, routes, and EVE-Scout connections added by hand.
- Sign-in through Alliance Auth, including copied EVE tokens that are kept when a refresh fails.
- Discord access for a linked server, nicknames taken from the main character, and map editing for members.
- A self-hosted image that serves the map and its live updates.

### Changed

- The Alliance Auth package version is stamped from the git tag.

### Fixed

- Character tracking no longer stalls after a quiet period.
- Signing in no longer lands on the raw text of a background request.
- Scripts added by the frontend build are covered by the page's content security policy.

### Security

- The content security policy stays strict. Scripts need a nonce, and the live-update host is limited to this install.
- Dependency patches for issues reported in the development toolchain. ([#16](https://github.com/Thrainkrilleve/wormies/pull/16))
- The published image pins its language runtime and does not store sessions on the container disk.

[Unreleased]: https://github.com/Thrainkrilleve/wormies/compare/v0.1.6...HEAD
[0.1.6]: https://github.com/Thrainkrilleve/wormies/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/Thrainkrilleve/wormies/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/Thrainkrilleve/wormies/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/Thrainkrilleve/wormies/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/Thrainkrilleve/wormies/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/Thrainkrilleve/wormies/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/Thrainkrilleve/wormies/releases/tag/v0.1.0
