# Compatibility

XuanQiao aims to cover the Discord developer platform, not just the subset implemented
by Hikari.

The authoritative, continuously updated matrix is
[`API_COVERAGE.md`](https://github.com/tangsan1337/XuanQiao/blob/master/API_COVERAGE.md). It records, for every REST resource,
Gateway event and voice feature:

- whether Hikari implements it,
- whether XuanQiao implements it,
- the official source used for the audit,
- the test status.

## Audit baseline

| Item | Value |
|---|---|
| Audit date | 2026-12-11 |
| Discord REST API | v10 |
| Gateway (main WebSocket) | v10 |
| Voice Gateway | v8 |
| DAVE protocol | v1 |
| Primary sources | docs.discord.com, discord/discord-api-docs, discord/dave-protocol, discord/libdave |
| Secondary source | libs.advaith.io comparison table |

The main Gateway/REST version and the Voice Gateway version are separate axes. XuanQiao
connects to the main Gateway with `?v=10`; the voice WebSocket uses `?v=8`, the highest
version documented by Discord. Requesting a newer voice version does not upgrade the
protocol: Discord silently uses the latest available version.

## Status meanings

- **Implemented** — endpoint/event/feature is parsed, exposed with types, and has tests.
- **Partially Implemented** — usable, but some payload fields, sub-features or live
  verification are missing.
- **Missing** — not implemented yet.
- **Not Applicable** — not part of the bot/application API (for example Social SDK
  lobbies).
- **Blocked by Discord** — documented but unavailable to bots, or referenced without
  a contract in the official documentation.

## Known gaps (as of the audit date)

- Guild-scoped role connection endpoints are not present in the current official
  Discord documentation, so they cannot be implemented against a verified contract.
- There is no video / Go Live transport pipeline yet. DAVE can protect video frames,
  but the media plane currently carries Opus audio only.
- Live Discord integration tests for voice/DAVE are a release checklist item, not part
  of the default unit suite.

Soundboard, subscriptions, invite target users, application identity profiles
(game stats), computed permission endpoints, public guild widgets,
`THREAD_MEMBER_UPDATE`, `VOICE_CHANNEL_EFFECT_SEND` and Gateway opcode 31 are
implemented with unit tests.

The full endpoint-by-endpoint audit, including the deprecated and
not-applicable routes, is documented in
[`docs/audit/official-api-audit.md`](../audit/official-api-audit.md).

These gaps are tracked explicitly so that the project does not overstate coverage.
