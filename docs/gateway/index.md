# Gateway

XuanQiao uses Discord Gateway v10.

## Lifecycle

1. `GET /gateway/bot` for the recommended URL and shard count.
2. Open a compressed or plain WebSocket to `wss://gateway.discord.gg/?v=10&encoding=json`.
3. Receive `Hello` (opcode 10) and start heartbeats.
4. Send `Identify` (opcode 2) or `Resume` (opcode 6).
5. Dispatch typed events to the event manager.
6. On `Reconnect` (opcode 7) close, reconnect and resume.
7. On `Invalid Session` (opcode 9) either resume or identify again.

`GatewayBot` manages this automatically, including zlib compression, member chunking
and shard health.

## Sharding

`GatewayBot(shard_count=...)` overrides Discord's recommendation. Each `GatewayShard`
has its own WebSocket, ratelimiter and heartbeat. `bot.shards` exposes them by ID.

`shard_count` must not shrink while a session is resumable; Discord rejects shard
count changes on resume.

## Intents

Intents are required to receive most events. Always request the minimum set:

```python
intents = xq.Intents.GUILD_MESSAGES | xq.Intents.MESSAGE_CONTENT
bot = xq.GatewayBot(token, intents=intents)
```

Privileged intents (`GUILD_MEMBERS`, `GUILD_PRESENCES`, `MESSAGE_CONTENT`) must be
enabled in the Developer Portal.

## Events

All events are immutable `attrs` classes exported from `xuanqiao`. Register handlers
with decorators or `bot.listen`:

```python
@bot.listen()
async def on_member_join(event: xq.MemberCreateEvent) -> None:
    ...
```

The following event families are implemented:

- application, auto moderation, channels and threads
- guilds, members, roles, invites, integrations, webhooks, soundboard sounds
- messages, reactions, polls
- interactions, stage instances, scheduled events
- monetization entitlements and subscriptions
- voice state/server updates, voice channel effects
- lifecycle (`StartingEvent`, `StartedEvent`, `StoppingEvent`, `StoppedEvent`)

`GatewayShard.request_soundboard_sounds([guild_id, ...])` sends opcode 31; the
response arrives as one `SoundboardSoundsEvent` per guild.

For known gaps, see [compatibility](../compatibility/index.md).
