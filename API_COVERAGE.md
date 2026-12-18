# Discord API Coverage Matrix

**Project:** XuanQiao (玄桥)
**Audit date:** 2026-12-11
**Discord REST API:** v10
**Gateway:** v10
**Voice Gateway:** v8
**DAVE protocol:** v1
**Primary sources:** <https://docs.discord.com/developers/>, <https://github.com/discord/discord-api-docs>, <https://daveprotocol.com/>, <https://github.com/discord/libdave>
**Secondary source:** <https://libs.advaith.io/>

The REST/Gateway API version and the Voice Gateway version are independent axes. Discord
currently documents REST/Gateway v10 and Voice Gateway v8 as the recommended version;
v8 is the highest voice version that exists, so `?v=10` on a voice socket would not select
a newer protocol (Discord would silently fall back to the latest available version, which
is 8). See `developers/topics/voice-connections.mdx`, "Voice Gateway Versioning".

## Status legend

| Status | Meaning |
|---|---|
| **Implemented** | Complete public API, typed payloads, tests. |
| **Partially Implemented** | Usable, but some fields/sub-features or live verification are missing. |
| **Missing** | Not implemented. |
| **Not Applicable** | Not part of the bot/application platform API. |
| **Blocked by Discord** | Documented but unavailable to bots, or referenced without a documented contract. |

The Hikari column records the upstream state at the audit date. The XuanQiao column
records the state of this repository, not a roadmap promise. A class existing is not
enough for "Implemented": payload construction/parsing and tests are required.

---

## 1. REST API

### Users

| Capability | Endpoint(s) | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|---|
| Get current user | `GET /users/@me` | Implemented | Implemented | Official Docs | Unit |
| Modify current user | `PATCH /users/@me` | Implemented | Implemented | Official Docs | Unit |
| Get current user guilds | `GET /users/@me/guilds` | Implemented | Implemented | Official Docs | Unit |
| Leave guild | `DELETE /users/@me/guilds/{guild}` | Implemented | Implemented | Official Docs | Unit |
| Get current user connections | `GET /users/@me/connections` | Implemented | Implemented | Official Docs | Unit |
| Get user | `GET /users/{user}` | Implemented | Implemented | Official Docs | Unit |
| Create DM | `POST /users/@me/channels` | Implemented | Implemented | Official Docs | Unit |
| Create group DM | `POST /users/@me/channels` | Implemented | Implemented | Official Docs | Unit |
| Add group DM recipient | `PUT /channels/{channel}/recipients/{user}` | Implemented | Implemented | Official Docs | Unit |
| Remove group DM recipient | `DELETE /channels/{channel}/recipients/{user}` | Implemented | Implemented | Official Docs | Unit |
| Global application role connection | `GET/PUT/DELETE /users/@me/applications/{app}/role-connection` | Implemented | Implemented | Official Docs | Unit |
| Guild-scoped application role connection | `GET/PUT /users/@me/guilds/{guild}/applications/{app}/role-connection` | Missing | **Blocked by Discord** | Not in official docs | None |

### Applications

| Capability | Endpoint(s) | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|---|
| Get/edit current application | `GET/PATCH /applications/@me` | Implemented | Implemented | Official Docs | Unit |
| Get authorization information | `GET /applications/@me` (OAuth2 view) | Implemented | Implemented | Official Docs | Unit |
| Activity instance | `GET /applications/{app}/activity-instances/{instance}` | Implemented | Implemented | Official Docs | Unit |
| Role connection metadata | `GET/PUT /applications/{app}/role-connections/metadata` | Implemented | Implemented | Official Docs | Unit |
| Application emojis | `GET/POST/PATCH/DELETE /applications/{app}/emojis[/{emoji}]` | Implemented | Implemented | Official Docs | Unit |
| OAuth2 client credentials | `POST /oauth2/token` | Implemented | Implemented | Official Docs | Unit |
| OAuth2 authorization code | `POST /oauth2/token` | Implemented | Implemented | Official Docs | Unit |
| OAuth2 refresh | `POST /oauth2/token` | Implemented | Implemented | Official Docs | Unit |
| OAuth2 revoke | `POST /oauth2/token/revoke` | Implemented | Implemented | Official Docs | Unit |
| SKUs | `GET /applications/{app}/skus` | Implemented | Implemented | Official Docs | Unit |
| Entitlements | `GET/POST/DELETE /applications/{app}/entitlements[/{id}]` | Implemented | Implemented | Official Docs | Unit |
| Test entitlements | `POST/DELETE /applications/{app}/entitlements` | Implemented | Implemented | Official Docs | Unit |
| Consume entitlement | `POST /applications/{app}/entitlements/{id}/consume` | Implemented | Implemented | Official Docs | Unit |
| Subscriptions | `GET /skus/{sku}/subscriptions`, `GET /skus/{sku}/subscriptions/{id}` | Missing | Implemented | Official Docs | Unit |
| Application identity profiles / game stats | `GET/PATCH /applications/{app}/users/{user}/identities/{id}/profile`, `GET /users/{user}/application-identities/{app}`, `GET /applications/{app}/application-identities/{type}/{id}`, `POST /users/{user}/application-identities/{app}/{type}/{id}/delete` | Missing | Implemented | Official Docs | Unit |

### Guilds

| Capability | Endpoint(s) | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|---|
| Get guild / preview | `GET /guilds/{guild}`, `/preview` | Implemented | Implemented | Official Docs | Unit |
| Edit guild | `PATCH /guilds/{guild}` | Implemented | Implemented | Official Docs | Unit |
| Delete guild | `DELETE /guilds/{guild}` | Implemented | Implemented | Official Docs | Unit |
| Guild channels | CRUD + reorder | Implemented | Implemented | Official Docs | Unit |
| Media channels | `POST /guilds/{guild}/channels` (type 16) | Implemented | Implemented | Official Docs | Unit |
| Guild members | Get/list/search/edit/kick/ban/prune | Implemented | Implemented | Official Docs | Unit |
| Current member | `GET/PATCH /guilds/{guild}/members/@me` | Implemented | Implemented | Official Docs | Unit |
| Member roles | `PUT/DELETE /guilds/{guild}/members/{user}/roles/{role}` | Implemented | Implemented | Official Docs | Unit |
| Bans / bulk ban | `GET/PUT/DELETE /guilds/{guild}/bans` | Implemented | Implemented | Official Docs | Unit |
| Roles | CRUD + positions + member counts | Implemented | Implemented | Official Docs | Unit |
| Computed guild permissions | `GET /guilds/{guild}/permissions/member/{user}`, `/permissions/role/{role}` | Missing | Implemented | Official Docs | Unit |
| Emojis | CRUD | Implemented | Implemented | Official Docs | Unit |
| Stickers | CRUD | Implemented | Implemented | Official Docs | Unit |
| Invites | List guild invites | Implemented | Implemented | Official Docs | Unit |
| Integrations | List/delete | Implemented | Implemented | Official Docs | Unit |
| Widget settings | Get/edit | Implemented | Implemented | Official Docs | Unit |
| Public widget | `GET /guilds/{guild}/widget.json`, `/widget.png` | Missing | Implemented | Official Docs | Unit |
| Welcome screen | Get/edit | Implemented | Implemented | Official Docs | Unit |
| Onboarding | Get/edit | Implemented | Implemented | Official Docs | Unit |
| Vanity URL | Get | Implemented | Implemented | Official Docs | Unit |
| Templates | CRUD/sync | Implemented | Implemented | Official Docs | Unit |
| Incident actions | `PUT /guilds/{guild}/incident-actions` | Implemented | Implemented | Official Docs | Unit |
| Voice regions | `GET /guilds/{guild}/regions` | Implemented | Implemented | Official Docs | Unit |
| Audit log | `GET /guilds/{guild}/audit-logs` | Implemented | Implemented | Official Docs | Unit |
| AutoMod rules | CRUD | Implemented | Implemented | Official Docs | Unit |
| Scheduled events | CRUD + users | Implemented | Implemented | Official Docs | Unit |
| Soundboard sounds | Default list, guild list/get/create/edit/delete | Missing | Implemented | Official Docs | Unit |
| Guild role connections | Guild-scoped role connection endpoints | Missing | **Blocked by Discord** | Not in official docs | None |

### Channels and messages

| Capability | Endpoint(s) | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|---|
| Channel CRUD | `GET/PATCH/DELETE /channels/{channel}` | Implemented | Implemented | Official Docs | Unit |
| Follow announcement channel | `POST /channels/{channel}/followers` | Implemented | Implemented | Official Docs | Unit |
| Permission overwrites | `PUT/DELETE /channels/{channel}/permissions/{overwrite}` | Implemented | Implemented | Official Docs | Unit |
| Computed channel permissions | `GET /channels/{channel}/permissions/member/{user}`, `/permissions/role/{role}` | Missing | Implemented | Official Docs | Unit |
| Channel invites | List/create | Implemented | Implemented | Official Docs | Unit |
| Typing indicator | `POST /channels/{channel}/typing` | Implemented | Implemented | Official Docs | Unit |
| Pins | Get/pin/unpin | Implemented | Implemented | Official Docs | Unit |
| Voice channel status | `PUT /channels/{channel}/voice-status` | Implemented | Implemented | Official Docs | Unit |
| Messages | Get/list/create/edit/delete | Implemented | Implemented | Official Docs | Unit |
| Bulk delete | `POST /channels/{channel}/messages/bulk-delete` | Implemented | Implemented | Official Docs | Unit |
| Crosspost | `POST /channels/{channel}/messages/{message}/crosspost` | Implemented | Implemented | Official Docs | Unit |
| Forward | `POST /channels/{channel}/messages/{message}/forward` | Implemented | Implemented | Official Docs | Unit |
| Voice messages | Create/edit webhook + interaction | Implemented | Implemented | Official Docs | Unit |
| Reactions | Add/remove/list/clear | Implemented | Implemented | Official Docs | Unit |
| Threads | Create/join/leave/members/archived/active | Implemented | Implemented | Official Docs | Unit |
| Forum posts | Create/list | Implemented | Implemented | Official Docs | Unit |
| Polls | Get voters / end poll | Implemented | Implemented | Official Docs | Unit |
| Webhooks | CRUD + execute + messages | Implemented | Implemented | Official Docs | Unit |
| Send soundboard sound | `POST /channels/{channel}/send-soundboard-sound` | Missing | Implemented | Official Docs | Unit |

### Interactions and application commands

| Capability | Endpoint(s) | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|---|
| Interaction callback | `POST /interactions/{id}/{token}/callback` | Implemented | Implemented | Official Docs | Unit |
| Deferred response | Callback type 5/6 | Implemented | Implemented | Official Docs | Unit |
| Autocomplete response | Callback type 8 | Implemented | Implemented | Official Docs | Unit |
| Modal response | Callback type 9 | Implemented | Implemented | Official Docs | Unit |
| Interaction follow-up/edit/delete | Webhook-style endpoints | Implemented | Implemented | Official Docs | Unit |
| Voice message interaction response | Interaction voice endpoints | Implemented | Implemented | Official Docs | Unit |
| Global application commands | CRUD + bulk overwrite | Implemented | Implemented | Official Docs | Unit |
| Guild application commands | CRUD + bulk overwrite | Implemented | Implemented | Official Docs | Unit |
| Command permissions | Get/set guild command permissions | Implemented | Implemented | Official Docs | Unit |
| Components V2 | Layout components in messages/modals (Container, Section, Collapsible, Overflow Menu, Media Gallery, Separator, File, Thumbnail) | Implemented | Implemented | Official Docs | Unit |
| Buttons / select menus / text inputs | All component types, including Menu Action Items and Color Picker | Implemented | Implemented | Official Docs | Unit |
| Modal components | Label, File Upload, Radio Group, Checkbox Group, Checkbox, Color Picker, Text Display | Implemented | Implemented | Official Docs | Unit |

### Stage, voice, invites, gateway

| Capability | Endpoint(s) | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|---|
| Stage instances | CRUD | Implemented | Implemented | Official Docs | Unit |
| Voice regions | `GET /voice/regions` | Implemented | Implemented | Official Docs | Unit |
| Current user voice state | `GET /guilds/{guild}/voice-states/@me` | Implemented | Implemented | Official Docs | Unit |
| Edit voice state | `PATCH /guilds/{guild}/voice-states/{user}` | Implemented | Implemented | Official Docs | Unit |
| Voice connection | Voice Gateway v8 + UDP/RTP | Not Implemented (management only) | **Partially Implemented** | Official Docs | Unit + native |
| Invite resolve/delete | `GET/DELETE /invites/{code}` | Implemented | Implemented | Official Docs | Unit |
| Invite target users | `GET/PUT /invites/{code}/target-users`, add/remove/bulk/job-status | Missing | Implemented | Official Docs | Unit |
| Gateway URL/bot info | `GET /gateway`, `/gateway/bot` | Implemented | Implemented | Official Docs | Unit |
| Sticker packs | Get/list | Implemented | Implemented | Official Docs | Unit |
| Lobbies | Lobby API | Missing | **Not Applicable** | Social SDK | None |
| RPC | Local RPC server | Missing | **Not Applicable** | RPC docs | None |
| Social commerce / game shops | Game Shop API | Missing | **Not Applicable** | Social commerce docs | None |

---

## 2. Gateway events

All event payloads use Gateway v10. "Intent" is the required intent where relevant.

| Event | Intent | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|---|
| READY | — | Implemented | Implemented | Official Docs | Unit |
| RESUMED | — | Implemented | Implemented | Official Docs | Unit |
| RATE_LIMITED | — | Implemented | Implemented | Official Docs | Unit |
| APPLICATION_COMMAND_PERMISSIONS_UPDATE | — | Implemented | Implemented | Official Docs | Unit |
| AUTO_MODERATION_RULE_CREATE | AUTO_MODERATION_CONFIGURATION | Implemented | Implemented | Official Docs | Unit |
| AUTO_MODERATION_RULE_UPDATE | AUTO_MODERATION_CONFIGURATION | Implemented | Implemented | Official Docs | Unit |
| AUTO_MODERATION_RULE_DELETE | AUTO_MODERATION_CONFIGURATION | Implemented | Implemented | Official Docs | Unit |
| AUTO_MODERATION_ACTION_EXECUTION | AUTO_MODERATION_EXECUTION | Implemented | Implemented | Official Docs | Unit |
| CHANNEL_CREATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| CHANNEL_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| CHANNEL_DELETE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| CHANNEL_INFO | GUILDS | Implemented | Implemented | Official Docs | Unit |
| CHANNEL_PINS_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| THREAD_CREATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| THREAD_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| THREAD_DELETE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| THREAD_LIST_SYNC | GUILDS | Implemented | Implemented | Official Docs | Unit |
| THREAD_MEMBER_UPDATE | GUILDS | Missing | Implemented | Official Docs | Unit |
| THREAD_MEMBERS_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| ENTITLEMENT_CREATE | — | Implemented | Implemented | Official Docs | Unit |
| ENTITLEMENT_UPDATE | — | Implemented | Implemented | Official Docs | Unit |
| ENTITLEMENT_DELETE | — | Implemented | Implemented | Official Docs | Unit |
| GUILD_CREATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| GUILD_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| GUILD_DELETE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| GUILD_AUDIT_LOG_ENTRY_CREATE | GUILD_MODERATION | Implemented | Implemented | Official Docs | Unit |
| GUILD_BAN_ADD | GUILD_MODERATION | Implemented | Implemented | Official Docs | Unit |
| GUILD_BAN_REMOVE | GUILD_MODERATION | Implemented | Implemented | Official Docs | Unit |
| GUILD_EMOJIS_UPDATE | GUILD_EXPRESSIONS | Implemented | Implemented | Official Docs | Unit |
| GUILD_STICKERS_UPDATE | GUILD_EXPRESSIONS | Implemented | Implemented | Official Docs | Unit |
| GUILD_INTEGRATIONS_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| GUILD_MEMBER_ADD | GUILD_MEMBERS | Implemented | Implemented | Official Docs | Unit |
| GUILD_MEMBER_REMOVE | GUILD_MEMBERS | Implemented | Implemented | Official Docs | Unit |
| GUILD_MEMBER_UPDATE | GUILD_MEMBERS | Implemented | Implemented | Official Docs | Unit |
| GUILD_MEMBERS_CHUNK | GUILD_MEMBERS | Implemented | Implemented | Official Docs | Unit |
| GUILD_ROLE_CREATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| GUILD_ROLE_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| GUILD_ROLE_DELETE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| GUILD_SCHEDULED_EVENT_CREATE | GUILD_SCHEDULED_EVENTS | Implemented | Implemented | Official Docs | Unit |
| GUILD_SCHEDULED_EVENT_UPDATE | GUILD_SCHEDULED_EVENTS | Implemented | Implemented | Official Docs | Unit |
| GUILD_SCHEDULED_EVENT_DELETE | GUILD_SCHEDULED_EVENTS | Implemented | Implemented | Official Docs | Unit |
| GUILD_SCHEDULED_EVENT_USER_ADD | GUILD_SCHEDULED_EVENTS | Implemented | Implemented | Official Docs | Unit |
| GUILD_SCHEDULED_EVENT_USER_REMOVE | GUILD_SCHEDULED_EVENTS | Implemented | Implemented | Official Docs | Unit |
| GUILD_SOUNDBOARD_SOUND_CREATE | GUILD_EXPRESSIONS | Missing | Implemented | Official Docs | Unit |
| GUILD_SOUNDBOARD_SOUND_UPDATE | GUILD_EXPRESSIONS | Missing | Implemented | Official Docs | Unit |
| GUILD_SOUNDBOARD_SOUND_DELETE | GUILD_EXPRESSIONS | Missing | Implemented | Official Docs | Unit |
| GUILD_SOUNDBOARD_SOUNDS_UPDATE | GUILD_EXPRESSIONS | Missing | Implemented | Official Docs | Unit |
| SOUNDBOARD_SOUNDS | — | Missing | Implemented | Official Docs | Unit |
| INTEGRATION_CREATE | GUILD_INTEGRATIONS | Implemented | Implemented | Official Docs | Unit |
| INTEGRATION_UPDATE | GUILD_INTEGRATIONS | Implemented | Implemented | Official Docs | Unit |
| INTEGRATION_DELETE | GUILD_INTEGRATIONS | Implemented | Implemented | Official Docs | Unit |
| INTERACTION_CREATE | — | Implemented | Implemented | Official Docs | Unit |
| INVITE_CREATE | GUILD_INVITES | Implemented | Implemented | Official Docs | Unit |
| INVITE_DELETE | GUILD_INVITES | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_CREATE | GUILD_MESSAGES / DM_MESSAGES | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_UPDATE | GUILD_MESSAGES / DM_MESSAGES | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_DELETE | GUILD_MESSAGES / DM_MESSAGES | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_DELETE_BULK | GUILD_MESSAGES | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_REACTION_ADD | GUILD_MESSAGE_REACTIONS | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_REACTION_REMOVE | GUILD_MESSAGE_REACTIONS | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_REACTION_REMOVE_ALL | GUILD_MESSAGE_REACTIONS | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_REACTION_REMOVE_EMOJI | GUILD_MESSAGE_REACTIONS | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_POLL_VOTE_ADD | GUILD_MESSAGE_POLLS / DM_POLLS | Implemented | Implemented | Official Docs | Unit |
| MESSAGE_POLL_VOTE_REMOVE | GUILD_MESSAGE_POLLS / DM_POLLS | Implemented | Implemented | Official Docs | Unit |
| PRESENCE_UPDATE | GUILD_PRESENCES | Implemented | Implemented | Official Docs | Unit |
| STAGE_INSTANCE_CREATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| STAGE_INSTANCE_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| STAGE_INSTANCE_DELETE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| SUBSCRIPTION_CREATE | — | Missing | Implemented | Official Docs | Unit |
| SUBSCRIPTION_UPDATE | — | Missing | Implemented | Official Docs | Unit |
| SUBSCRIPTION_DELETE | — | Missing | Implemented | Official Docs | Unit |
| TYPING_START | GUILD_MESSAGE_TYPING / DM_TYPING | Implemented | Implemented | Official Docs | Unit |
| USER_UPDATE | — | Implemented | Implemented | Official Docs | Unit |
| VOICE_CHANNEL_EFFECT_SEND | GUILD_VOICE_STATES | Missing | Implemented | Official Docs | Unit |
| VOICE_CHANNEL_START_TIME_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| VOICE_CHANNEL_STATUS_UPDATE | GUILDS | Implemented | Implemented | Official Docs | Unit |
| VOICE_STATE_UPDATE | GUILD_VOICE_STATES | Implemented | Implemented | Official Docs | Unit |
| VOICE_SERVER_UPDATE | — | Implemented | Implemented | Official Docs | Unit |
| WEBHOOKS_UPDATE | GUILD_WEBHOOKS | Implemented | Implemented | Official Docs | Unit |

---

## 3. Gateway opcodes and features

| Feature | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|
| Identify / Resume / Heartbeat / Presence | Implemented | Implemented | Official Docs | Unit |
| Request Guild Members (op 8) | Implemented | Implemented | Official Docs | Unit |
| Request Soundboard Sounds (op 31) | Missing | Implemented | Official Docs | Unit |
| Request Channel Info (op 43) | Implemented | Implemented | Official Docs | Unit |
| Zlib compression | Implemented | Implemented | Official Docs | Unit |
| Sharding | Implemented | Implemented | Official Docs | Unit |
| Session resume | Implemented | Implemented | Official Docs | Unit |
| Guild member chunking | Implemented | Implemented | Official Docs | Unit |
| Gateway capabilities field | Implemented | Implemented | Official Docs | Unit |

---

## 4. Voice and DAVE

| Feature | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|
| Voice channel connection management | Implemented (interface only) | Implemented | Voice Docs | Unit |
| Voice Gateway v8 WebSocket | Not Implemented | **Implemented** | Voice Docs | Unit |
| Identify / Hello / Heartbeat with `seq_ack` | Not Implemented | **Implemented** | Voice Docs | Unit |
| Voice resume | Not Implemented | **Implemented** | Voice Docs | Unit |
| Session description | Not Implemented | **Implemented** | Voice Docs | Unit |
| UDP socket + keep-alive | Not Implemented | **Implemented** | Voice Docs | Unit |
| IP discovery | Not Implemented | **Implemented** | Voice Docs | Local UDP test |
| RTP framing (fixed header, CSRC, extension preamble) | Not Implemented | **Implemented** | RFC 3550 / Voice Docs | Unit |
| RTP sequence/timestamp | Not Implemented | **Implemented** | Voice Docs | Unit |
| AEAD AES-256-GCM RTP Size | Not Implemented | **Implemented** | Voice Docs | Unit |
| AEAD XChaCha20-Poly1305 RTP Size | Not Implemented | **Implemented** | Voice Docs | Unit |
| Deprecated xsalsa modes | Not Implemented | **Not Implemented (intentional)** | Voice Docs | — |
| Media sink wants (op 15) | Not Implemented | **Implemented** | Voice Docs | Unit |
| Speaking state | Not Implemented | **Implemented** | Voice Docs | Unit |
| Opus encode | Not Implemented | **Implemented** | Voice Docs | Native test |
| Opus decode + PLC | Not Implemented | **Implemented** | Voice Docs | Native test |
| PCM 48 kHz stereo 20 ms | Not Implemented | **Implemented** | Voice Docs | Unit |
| Audio player / queue / pause / volume | Not Implemented | **Implemented** | Project design | Unit |
| Audio receive + sinks | Not Implemented | **Implemented** | Project design | Unit |
| FFmpeg/WAV/PCM sources | Not Implemented | **Implemented** | Project design | Unit |
| DAVE protocol negotiation | Not Implemented | **Implemented** | DAVE whitepaper | Unit |
| DAVE MLS external sender | Not Implemented | **Implemented** | DAVE whitepaper | Unit + native |
| DAVE key packages | Not Implemented | **Implemented** | DAVE whitepaper | Unit + native |
| DAVE proposals / commit / welcome | Not Implemented | **Implemented** | DAVE whitepaper | Unit + native |
| DAVE epoch transitions | Not Implemented | **Implemented** | DAVE whitepaper | Unit |
| DAVE frame encryption (AES-128-GCM) | Not Implemented | **Implemented via backend** | DAVE whitepaper | Native |
| DAVE passthrough / downgrade safety | Not Implemented | **Implemented** | Voice Docs | Unit |
| DAVE recognized users | Not Implemented | **Implemented** | Voice Docs | Unit |
| Official libdave backend | Not Implemented | **Partially Implemented** | libdave | Native session test |
| davey backend | Not Implemented | **Implemented** | davey | Unit |
| Stage channel exemption | Not Implemented | **Implemented (`enable_dave=False`)** | Voice Docs | Unit |
| Live Discord voice integration test | None | **Missing (release checklist)** | Voice Docs | None |
| Video / Go Live encryption | Not Implemented | **Partially Implemented (DAVE backend supports video; no video pipeline)** | DAVE whitepaper | None |

---

## 5. Feature checklist (libs.advaith.io plus additions)

| Feature | In Hikari | In XuanQiao | Source | Tests |
|---|---|---|---|---|
| Slash commands | Implemented | Implemented | Official Docs | Unit |
| Buttons | Implemented | Implemented | Official Docs | Unit |
| Select menus (text/channel/role/user/mentionable) | Implemented | Implemented | Official Docs | Unit |
| Threads | Implemented | Implemented | Official Docs | Unit |
| Guild stickers | Implemented | Implemented | Official Docs | Unit |
| Context menus (user/message commands) | Implemented | Implemented | Official Docs | Unit |
| Autocomplete | Implemented | Implemented | Official Docs | Unit |
| Scheduled events | Implemented | Implemented | Official Docs | Unit |
| Timeouts (communication disabled) | Implemented | Implemented | Official Docs | Unit |
| Modals | Implemented | Implemented | Official Docs | Unit |
| Permissions v2 | Implemented | Implemented | Official Docs | Unit |
| Computed permissions | Missing | Implemented | Official Docs | Unit |
| Public guild widget | Missing | Implemented | Official Docs | Unit |
| AutoMod | Implemented | Implemented | Official Docs | Unit |
| Localization | Implemented | Implemented | Official Docs | Unit |
| Forums | Implemented | Implemented | Official Docs | Unit |
| Monetization (SKUs/entitlements) | Partial | Implemented (SKUs/entitlements) | Official Docs | Unit |
| Monetization (subscriptions) | Missing | Implemented | Official Docs | Unit |
| User apps / user-installable apps | Implemented | Implemented | Official Docs | Unit |
| Polls | Implemented | Implemented | Official Docs | Unit |
| Message forwarding | Missing | Implemented | Official Docs | Unit |
| Application emoji | Implemented | Implemented | Official Docs | Unit |
| Components V2 | Implemented | Implemented | Official Docs | Unit |
| Soundboard | Missing | Implemented | Official Docs | Unit |
| Voice / E2EE | Missing | **Partially Implemented** | Voice Docs | Unit + native |
| DAVE E2EE | Missing | **Partially Implemented** | DAVE | Unit + native |
| Incident actions | Implemented | Implemented | Official Docs | Unit |
| Media channels | Implemented | Implemented | Official Docs | Unit |
| Voice messages | Implemented | Implemented | Official Docs | Unit |
| Application activity instances | Implemented | Implemented | Official Docs | Unit |
| Linked roles (global) | Implemented | Implemented | Official Docs | Unit |
| Linked roles (guild-scoped) | Missing | **Blocked by Discord** | Not in official docs | None |
| Application identity profiles (game stats) | Missing | Implemented | Official Docs | Unit |
| Community invite target users | Missing | Implemented | Official Docs | Unit |
| Lobbies / Social SDK | Missing | **Not Applicable** | Social SDK | None |

---

## 6. Prioritised gap closure plan

1. **Live voice/DAVE verification** — two-client test guild, MLS join/leave and epoch
   transitions, audio round-trip, privacy-code match. This is the largest remaining
   risk because unit tests cannot prove interoperability.
2. **Guild-scoped role connections** — the routes are not present in the current
   official Discord documentation, so they cannot be implemented against a verified
   contract. Revisit when Discord documents them.
3. **Video / Go Live pipeline** — DAVE already protects video frames, but there is no
   video transport layer yet.

Soundboard, subscriptions, invite target users, application identity profiles,
computed permission endpoints, public guild widgets, `THREAD_MEMBER_UPDATE` and
`VOICE_CHANNEL_EFFECT_SEND` were implemented after this matrix was first written.
Every step must add tests and update this file with the audit date and official
source.
