# 缓存

网关会在内存中缓存服务器、频道、成员、消息等实体。该缓存默认启用，可通过 `bot.cache`
访问：

```python
import xuanqiao

bot = xuanqiao.GatewayBot("TOKEN")

guild = bot.cache.get_guild(123456789012345678)
member = bot.cache.get_member(guild, 234567890123456789)
```

在 Arc 中使用 `client.cache`，它是 `client.app.cache` 的快捷方式。

只有网关客户端才有缓存。`RESTBot` 不接收网关事件，因此 `RESTBot` 没有 `cache` 属性。

## 启用和禁用组件

缓存组件是 [`xuanqiao.api.config.CacheComponents`](https://tangsan1337.github.io/XuanQiao/reference/api/config/) 上彼此独立
的标志位：

| 标志 | 缓存内容 |
| --- | --- |
| `GUILDS` | 服务器，包括可用性 |
| `GUILD_CHANNELS` | 服务器内的频道 |
| `GUILD_THREADS` | 服务器内的子区 |
| `MEMBERS` | 服务器成员 |
| `ROLES` | 服务器角色 |
| `INVITES` | 邀请 |
| `EMOJIS` | 服务器与应用表情 |
| `PRESENCES` | 成员在线状态 |
| `VOICE_STATES` | 语音状态 |
| `MESSAGES` | 最近的消息 |
| `ME` | 机器人自身用户 |
| `DM_CHANNEL_IDS` | 私信频道 ID |
| `GUILD_STICKERS` | 服务器贴纸 |

`CacheComponents.ALL` 组合了所有标志，而 `CacheComponents.NONE` 完全禁用缓存。标志可以
用 `|` 组合：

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

禁用某个组件可减少内存占用，但此后所有依赖它的内容（权限检查、`member.roles`、消息作者
等）都必须改为通过 REST 获取。

## 设置

[`xuanqiao.impl.config.CacheSettings`](https://tangsan1337.github.io/XuanQiao/reference/impl/config/) 控制这些限制：

| 选项 | 默认值 | 说明 |
| --- | --- | --- |
| `components` | `CacheComponents.ALL` | 要缓存哪些组件。 |
| `max_messages` | `300` | 最多缓存的消息数；最早的消息会先被淘汰。 |
| `max_dm_channel_ids` | `50` | 最多缓存的私信频道 ID 数。 |
| `only_my_member` | `False` | 每个服务器只缓存机器人自身的成员对象。 |

```python
import xuanqiao

bot = xuanqiao.GatewayBot(
    "TOKEN",
    cache_settings=xuanqiao.impl.config.CacheSettings(max_messages=1000, only_my_member=True),
)
```

## 视图

诸如 `get_guild` 的查询会返回缓存对象或 `None`。批量访问通过
[`CacheView`](https://tangsan1337.github.io/XuanQiao/reference/api/cache/) 进行，它是一个不可变快照，行为类似
`typing.Mapping`，并提供 `get_item_at(index)` 用于按位置访问：

```python
members = bot.cache.get_members_view_for_guild(guild)
print(len(members), bot.cache.get_me())

for channel in bot.cache.get_guild_channels_view_for_guild(guild).values():
    print(channel.name)
```

按服务器和按频道的变体（`get_roles_view_for_guild`、
`get_voice_states_view_for_channel` 等）可以避免扫描整个缓存。

## 更新方式

缓存先从 `READY` 和服务器事件填充，随后由每个对应的创建/更新/删除事件保持同步：消息在
编辑时更新、删除时移除，成员与在线状态一起更新，角色和频道在所属服务器刷新时重写。

对象内部维护引用计数，因此你持有引用的缓存对象在使用期间不会被淘汰；消息淘汰遵循
`max_messages`。

由于缓存的新鲜度取决于机器人收到的事件，请把它当作快速路径，而不是事实来源。需要保证
值时请使用 REST：

```python
member = bot.cache.get_member(guild, user) or await bot.rest.fetch_member(guild, user)
```

## 自定义缓存

[`xuanqiao.api.cache.MutableCache`](https://tangsan1337.github.io/XuanQiao/reference/api/cache/) 是网关写入的接口，
[`xuanqiao.impl.cache.CacheImpl`](https://tangsan1337.github.io/XuanQiao/reference/impl/cache/) 是默认实现。自定义客户端类
可以实现该接口以提供自己的缓存；网关只使用 `Cache` 的读取侧和 `MutableCache` 的写入侧。
