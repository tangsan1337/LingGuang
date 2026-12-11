# Architecture overview

XuanQiao has three layers with explicit boundaries.

## 1. Discord core (`xuanqiao/`)

The core is derived from Hikari and keeps its battle-tested mechanisms:

- `impl/gateway_bot.py`, `impl/shard.py`, `impl/rest.py`, `impl/buckets.py`
  — Gateway lifecycle, sharding, REST routing and rate limiting.
- `impl/event_manager.py`, `impl/event_factory.py` — raw dispatch to typed events.
- `impl/cache.py`, `impl/entity_factory.py` — entity construction and caching.
- `api/` — abstract interfaces (`RESTClient`, `EventManager`, `Cache`, ...).
- Domain modules (`guilds.py`, `channels.py`, `messages.py`, `interactions/`, ...)
  — immutable, typed Discord models.

`GatewayBot` wires the components together. Nothing in the voice subsystem reaches
into the core beyond the small `VoiceComponent` interface, the event manager and the
shard API.

## 2. Command framework (`xuanqiao/arc/`)

Arc is integrated as a first-class subpackage instead of an external dependency:

- `client.py` — gateway and REST clients.
- `command/` — slash, message and user commands, groups and subcommands.
- `abc/` — options, hooks, checks, limiters and converters.
- `context.py` — interaction response helpers and autocomplete data.
- `extension.py`, `plugin.py` — extension loading and plugin bases.
- `internal/sync.py` — command synchronisation with Discord.

Dependency injection lives in `xuanqiao/alluka` (vendored BSD-3-Clause project) and is
re-exported as `arc.Injector`, `arc.inject`, `arc.InjectorOverridingContext`.

Arc used to import `hikari`; after the rename it imports `xuanqiao`, so there is one
model layer and one event system.

## 3. Voice subsystem (`xuanqiao/voice/`)

Voice is deliberately split into independent layers:

| Layer | Module | Responsibility |
|---|---|---|
| Control | `gateway.py` | WebSocket v8 handshake, heartbeats, select protocol, speaking, DAVE signalling |
| Media | `media.py` | UDP socket, RTP state, transport encryption, DAVE frame encrypt/decrypt |
| Transport | `udp.py`, `rtp.py`, `encryption.py` | Datagrams, IP discovery, RTP parsing, AEAD |
| E2EE | `dave/` | `libdave` (ctypes) and `davey` backends behind one protocol |
| Audio | `audio/` | Opus codec, sources, player, receiver |
| Public API | `connection.py` | Implements `api.voice.VoiceConnection`; composes the layers |

Dependencies point downward only: `connection` → `media`/`gateway` → transport/DAVE.
No layer contains a second copy of another layer's state machine.

### Connection sequence

1. `VoiceComponent.connect_to` sends gateway opcode 4 (voice state update) and waits
   for both `VOICE_STATE_UPDATE` and `VOICE_SERVER_UPDATE`.
2. `VoiceGateway` opens the voice WebSocket (`?v=8`), waits for `Hello`, sends
   `Identify` with `max_dave_protocol_version`, waits for `Ready`.
3. `VoiceMedia` opens UDP, performs IP discovery, and the gateway sends `Select
   Protocol` exactly once.
4. Discord replies with `Session Description`; transport encryption is installed and
   the audio receive loop starts.
5. If DAVE is negotiated, the gateway initialises a backend, sends a key package and
   handles proposals, commits, welcomes and transitions.

Voice server data is never cached between sessions; each reconnect uses the latest
`VOICE_SERVER_UPDATE`.

## Error model

- `xuanqiao.errors` contains core errors (`XuanQiaoError`, `HTTPError`, ...).
- `xuanqiao.voice.errors` contains voice-specific errors
  (`VoiceGatewayClosedError`, `EncryptionError`, `DaveUnavailableError`, ...).
- DAVE-required calls fail closed: if no backend is available, the connection closes
  with code `4017` instead of sending plaintext.
