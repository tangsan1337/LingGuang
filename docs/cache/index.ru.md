# Кэш

Шлюз хранит кэш гильдий, каналов, участников, сообщений и других сущностей в памяти. Он
включён по умолчанию и доступен как `bot.cache`:

```python
import xuanqiao

bot = xuanqiao.GatewayBot("TOKEN")

guild = bot.cache.get_guild(123456789012345678)
member = bot.cache.get_member(guild, 234567890123456789)
```

В Arc используйте `client.cache` — это сокращение для `client.app.cache`.

Кэш есть только у клиентов шлюза. `RESTBot` не получает события шлюза, поэтому у `RESTBot`
нет атрибута `cache`.

## Включение и отключение компонентов

Компоненты кэша — это независимые флаги в
[`xuanqiao.api.config.CacheComponents`](https://tangsan1337.github.io/XuanQiao/reference/api/config/):

| Флаг | Что кэшируется |
| --- | --- |
| `GUILDS` | Гильдии, включая доступность |
| `GUILD_CHANNELS` | Каналы внутри гильдий |
| `GUILD_THREADS` | Ветки внутри гильдий |
| `MEMBERS` | Участники гильдий |
| `ROLES` | Роли гильдий |
| `INVITES` | Приглашения |
| `EMOJIS` | Эмодзи гильдий и приложений |
| `PRESENCES` | Присутствия участников |
| `VOICE_STATES` | Голосовые состояния |
| `MESSAGES` | Последние сообщения |
| `ME` | Собственный пользователь бота |
| `DM_CHANNEL_IDS` | ID личных каналов |
| `GUILD_STICKERS` | Стикеры гильдий |

`CacheComponents.ALL` объединяет все флаги, а `CacheComponents.NONE` полностью отключает
кэш. Флаги можно комбинировать через `|`:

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

Отключение компонента снижает потребление памяти, но тогда всё, что от него зависит
(проверки прав, `member.roles`, авторы сообщений и т. д.), приходится получать через REST.

## Настройки

[`xuanqiao.impl.config.CacheSettings`](https://tangsan1337.github.io/XuanQiao/reference/impl/config/) управляет лимитами:

| Опция | По умолчанию | Описание |
| --- | --- | --- |
| `components` | `CacheComponents.ALL` | Какие компоненты кэшировать. |
| `max_messages` | `300` | Максимум кэшируемых сообщений; самые старые вытесняются первыми. |
| `max_dm_channel_ids` | `50` | Максимум кэшируемых ID личных каналов. |
| `only_my_member` | `False` | Кэшировать только объект собственного участника бота в каждой гильдии. |

```python
import xuanqiao

bot = xuanqiao.GatewayBot(
    "TOKEN",
    cache_settings=xuanqiao.impl.config.CacheSettings(max_messages=1000, only_my_member=True),
)
```

## Представления

Такие операции, как `get_guild`, возвращают кэшированный объект или `None`. Массовый
доступ идёт через [`CacheView`](https://tangsan1337.github.io/XuanQiao/reference/api/cache/) — неизменяемый снимок, который
ведёт себя как `typing.Mapping`, с `get_item_at(index)` для доступа по позиции:

```python
members = bot.cache.get_members_view_for_guild(guild)
print(len(members), bot.cache.get_me())

for channel in bot.cache.get_guild_channels_view_for_guild(guild).values():
    print(channel.name)
```

Варианты для гильдии и канала (`get_roles_view_for_guild`,
`get_voice_states_view_for_channel`, ...) позволяют не сканировать весь кэш.

## Как он обновляется

Кэш заполняется из `READY` и событий гильдий, а затем синхронизируется каждым
соответствующим событием создания/обновления/удаления: сообщения обновляются при
редактировании и удаляются при удалении, участники и присутствия обновляются вместе, а роли
и каналы перезаписываются при обновлении их гильдии.

Объекты хранят внутренние счётчики ссылок, поэтому кэшированный объект, на который у вас
есть ссылка, не вытесняется, пока он ещё используется; вытеснение сообщений следует
`max_messages`.

Поскольку кэш настолько свеж, насколько свежи полученные ботом события, считайте его
быстрым путём, а не источником истины. Когда нужно гарантированное значение, используйте
REST:

```python
member = bot.cache.get_member(guild, user) or await bot.rest.fetch_member(guild, user)
```

## Пользовательские кэши

[`xuanqiao.api.cache.MutableCache`](https://tangsan1337.github.io/XuanQiao/reference/api/cache/) — это интерфейс, в который
пишет шлюз, а [`xuanqiao.impl.cache.CacheImpl`](https://tangsan1337.github.io/XuanQiao/reference/impl/cache/) — реализация по
умолчанию. Пользовательские классы клиентов могут предоставить собственный кэш, реализовав
этот интерфейс; шлюз использует только читающую сторону `Cache` и пишущую сторону
`MutableCache`.
