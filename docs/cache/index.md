# Cache

The gateway keeps an in-memory cache of guilds, channels, members, messages and other
entities. It is enabled by default and is available as `bot.cache`:

```python
import xuanqiao

bot = xuanqiao.GatewayBot("TOKEN")

guild = bot.cache.get_guild(123456789012345678)
member = bot.cache.get_member(guild, 234567890123456789)
```

With Arc, use `client.cache`, which is a shortcut for `client.app.cache`.

Only gateway clients have a cache. A `RESTBot` does not receive gateway events, so
`RESTBot` has no `cache` attribute.

## Enabling and disabling components

Cache components are independent flags on
[`xuanqiao.api.config.CacheComponents`](../reference/api/config.md):

| Flag | Caches |
| --- | --- |
| `GUILDS` | Guilds, including availability |
| `GUILD_CHANNELS` | Channels inside guilds |
| `GUILD_THREADS` | Threads inside guilds |
| `MEMBERS` | Guild members |
| `ROLES` | Guild roles |
| `INVITES` | Invites |
| `EMOJIS` | Guild and application emojis |
| `PRESENCES` | Member presences |
| `VOICE_STATES` | Voice states |
| `MESSAGES` | Recent messages |
| `ME` | The bot's own user |
| `DM_CHANNEL_IDS` | DM channel IDs |
| `GUILD_STICKERS` | Guild stickers |

`CacheComponents.ALL` combines every flag and `CacheComponents.NONE` disables the cache
entirely. Flags can be combined with `|`:

```python
import xuanqiao
from xuanqiao.api import config as config_api

bot = xuanqiao.GatewayBot(
    "TOKEN",
    cache_settings=xuanqiao.impl.config.CacheSettings(
        components=config_api.CacheComponents.GUILDS
        | config_api.CacheComponents.GUILD_CHANNELS
        | config_api.CacheComponents.MEMBERS,
    ),
)
```

Disabling a component reduces memory use, but then everything depending on it (permission
checks, `member.roles`, message authors and so on) has to be fetched over REST instead.

## Settings

[`xuanqiao.impl.config.CacheSettings`](../reference/impl/config.md) controls the limits:

| Option | Default | Description |
| --- | --- | --- |
| `components` | `CacheComponents.ALL` | Which components to cache. |
| `max_messages` | `300` | Maximum cached messages; the oldest are evicted first. |
| `max_dm_channel_ids` | `50` | Maximum cached DM channel IDs. |
| `only_my_member` | `False` | Cache only the bot's own member object per guild. |

```python
import xuanqiao

bot = xuanqiao.GatewayBot(
    "TOKEN",
    cache_settings=xuanqiao.impl.config.CacheSettings(max_messages=1000, only_my_member=True),
)
```

## Views

Lookups such as `get_guild` return the cached object or `None`. Bulk access goes through
[`CacheView`](../reference/api/cache.md), an immutable snapshot that behaves like a
`typing.Mapping`, with `get_item_at(index)` for positional access:

```python
members = bot.cache.get_members_view_for_guild(guild)
print(len(members), bot.cache.get_me())

for channel in bot.cache.get_guild_channels_view_for_guild(guild).values():
    print(channel.name)
```

Per-guild and per-channel variants (`get_roles_view_for_guild`,
`get_voice_states_view_for_channel`, ...) avoid scanning the whole cache.

## How it is updated

The cache is populated from `READY` and guild events and then kept in sync by every
corresponding create/update/delete event: messages are updated on edit and removed on
delete, members and presences are updated together, and roles/channels are rewritten when
their guild is refreshed.

Objects hold internal reference counts so that a cached object you keep a reference to
is not evicted while it is still in use; message eviction follows `max_messages`.

Because the cache is only as fresh as the events the bot receives, treat it as a
fast path, not a source of truth. Use REST when you need a guaranteed value:

```python
member = bot.cache.get_member(guild, user) or await bot.rest.fetch_member(guild, user)
```

## Custom caches

[`xuanqiao.api.cache.MutableCache`](../reference/api/cache.md) is the interface the
gateway writes to, and [`xuanqiao.impl.cache.CacheImpl`](../reference/impl/cache.md) is
the default implementation. Custom client classes can supply their own cache by
implementing the interface; the gateway only uses the `Cache` read side and the
`MutableCache` write side.
