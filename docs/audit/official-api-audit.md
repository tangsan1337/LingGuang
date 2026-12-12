# Official Discord API audit

This audit verifies XuanQiao against the official Discord documentation and records
what is implemented, what is intentionally not implemented, and which parts of the
platform are restricted by Discord's policies.

## Audit baseline

| Item | Value |
|---|---|
| Audit date | 2026-12-11 |
| Source repository | [`discord/discord-api-docs`](https://github.com/discord/discord-api-docs) |
| Source commit | `b7cd95f` (2026-12-10, "Age Restricted Labels for Apps") |
| REST API | v10 |
| Gateway | v10 |
| Voice Gateway | v8 |
| DAVE | v1 |
| Reproduce | Compare `xuanqiao/internal/routes.py` and the `on_*` handlers in `impl/event_manager.py` with the sources above |

The source of truth is the official documentation repository. Third-party comparison
tables are not used for status decisions.

## Method

1. All `<Route method="...">...</Route>` entries are extracted from
   `developers/resources/*.mdx` (23 resource files). Markdown-linked path parameters
   are normalised to `{}` so that they can be compared with XuanQiao's route
   templates in `xuanqiao/internal/routes.py`.
2. All `####` event headings in `developers/events/gateway-events.mdx` are extracted
   and compared with the `on_*` handlers registered by `EventManagerImpl`.
3. Gateway and voice opcode tables in `developers/topics/opcodes-and-status-codes.mdx`
   are compared with `xuanqiao/impl/shard.py` and `xuanqiao/voice/gateway.py`.
4. Each documented endpoint is checked against the public REST surface in
   `xuanqiao/api/rest.py` and its implementation in `xuanqiao/impl/rest.py`.

## REST coverage

The resource documentation contains **214 unique method + path pairs**. XuanQiao
defines **223 routes**: the documented resources plus the OAuth2, interaction, and
Gateway endpoints that are documented in `developers/topics/` and
`developers/interactions/` rather than in `developers/resources/`.

All documented resource routes are implemented except the following groups.

| Missing route | Reason | Status |
|---|---|---|
| `GET/PATCH/DELETE /lobbies...` (15 routes) | Lobby API is part of the Social SDK and is not available to bots. | **Not Applicable** |
| `GET/PUT/DELETE /channels/{channel}/pins...` (3 routes) | These routes are explicitly marked **deprecated** in `message.mdx`; the current `/channels/{channel}/messages/pins` routes are implemented. | Deprecated |
| `PATCH /guilds/{guild}/members/@me/nick` | Explicitly marked **deprecated** in favour of `PATCH /guilds/{guild}/members/@me`, which is implemented. | Deprecated |
| `GET /applications/@me` | The equivalent documented OAuth2 endpoint `GET /oauth2/applications/@me` is implemented and used by `fetch_application`. | Equivalent |

Everything else in the resource documentation, including the recently added
application identity profile (game stats), soundboard, subscription, invite
target-user, computed permission, and public widget endpoints, is implemented with
unit tests.

The audit also found XuanQiao routes that are **not** in the current resource
documentation. They are kept for compatibility and are not counted as coverage:

- `DELETE /guilds/{guild}` and `GET/PATCH /guilds/{guild}/member-verification` —
  legacy Hikari endpoints that Discord no longer documents.
- `POST /guilds/templates/{template}` — unused legacy route; template creation uses
  the documented `POST /guilds/{guild}/templates`.
- OAuth2, interaction callback, and `/gateway` routes, which are documented in other
  sections of the official docs.

## Gateway coverage

- **Events:** all **79** documented Gateway events have a matching handler and typed
  event class. This includes `CHANNEL_INFO`, `VOICE_CHANNEL_STATUS_UPDATE`,
  `VOICE_CHANNEL_START_TIME_UPDATE`, soundboard, subscription, poll vote, and rate
  limit events.
- **Opcodes:** `0`–`4`, `6`–`11`, `31`, and `43` are implemented, including
  Request Soundboard Sounds and Request Channel Info.
- **Voice opcodes:** `0`–`9`, `11`, `13`, `15`, and the DAVE opcodes `21`–`31` are
  implemented.
- **Intents:** all documented intents are represented, including privileged intents.
  Privileged intents still require approval in the Developer Portal.

## Features that are not complete

These are tracked in
[`API_COVERAGE.md`](https://github.com/tangsan1337/XuanQiao/blob/master/API_COVERAGE.md) and are not claimed as
finished:

| Area | Status | Detail |
|---|---|---|
| Live voice/DAVE interoperability | Missing (release checklist) | Requires two real clients, a test guild, and token access. Unit tests cannot prove SFU interoperability. |
| Video / Go Live | Missing | DAVE can protect video frames, but there is no video transport pipeline in the media plane. |
| Voice resume | Implemented (live verification pending) | Opcode 7 reuses the original `session_id`, token, `seq_ack`, SSRC, transport key, DAVE group and player; a rejected resume falls back to a fresh identify. |
| libdave epoch / privacy code | Partially implemented | The official libdave C API used by XuanQiao does not expose epoch or privacy-code data; the `davey` backend provides more. |
| Guild-scoped role connections | Blocked by Discord | The routes are not present in the official documentation, so there is no verified contract to implement. |
| Lobbies, RPC, Social commerce | Not Applicable | These are Social SDK / local client APIs, not bot APIs. |

## What Discord permits

The audit also checks that the implemented surface is allowed for applications. The
Developer Terms of Service and Developer Policy are hosted externally at
`support-dev.discord.com`; the official API documentation repeats the constraints that
matter for a bot framework:

- **Bot accounts are the supported automation model.** Bots authenticate with a bot
  token and appear as `APP` users. Self-bots are prohibited: the OAuth2 documentation
  states that developers must refrain from automating standard user accounts outside
  of the OAuth2/bot API.
- **User-scoped actions require OAuth2.** Acting on behalf of a user is allowed only
  through OAuth2 bearer tokens with the required scopes. Bot tokens must not be used
  for user-only endpoints.
- **Application identity profiles require both sides.** The bot token identifies the
  application, and the target user must have authorized it with the
  `application_identities.write` OAuth2 scope.
- **Apps cannot vote in polls.** This is stated explicitly in the poll resource
  documentation.
- **Privileged intents require approval.** `GUILD_MEMBERS`, `GUILD_PRESENCES`, and
  `MESSAGE_CONTENT` must be enabled and approved in the Developer Portal.
- **Rate limits must be respected.** XuanQiao implements bucket-aware rate limiting,
  global rate limit handling, and retry/backoff; bypassing limits is not permitted.
- **Undocumented endpoints must not be relied on.** Guild-scoped role connection
  routes are therefore not implemented even though third-party tables mention them.
- **No spam, mass DM, or platform abuse.** These are policy violations independent of
  the API surface; the framework does not add helpers that bypass Discord's
  safeguards.

The following official capabilities are implemented and permitted for bots:

- REST and Gateway with all documented events and opcodes.
- Interactions, application commands, components, modals, and webhooks, including the
  Components V2 and modal-only types (`Label`, file upload, radio/checkbox groups,
  checkbox).
- Voice Gateway v8, UDP/RTP, Opus, transport encryption, and DAVE E2EE.
- Monetization (SKUs, entitlements, subscriptions).
- Soundboard, invite target users, application emojis, and application identity
  profiles.
- Computed permission endpoints and public guild widgets.

## Conclusion

XuanQiao covers the complete documented bot-facing REST surface, all documented
Gateway events and opcodes, and the full voice control/media stack. The remaining
items are either unavailable to bots, explicitly deprecated, blocked by missing
documentation, or require live interoperability testing that cannot be performed in
the unit-test environment.
