# Команды

Arc доступен как `xuanqiao.arc`. Он использует общий с XuanQiao слой моделей, систему
событий и билдеры ответов на взаимодействия.

## Клиенты

```python
import xuanqiao as xq
import xuanqiao.arc as arc

bot = xq.GatewayBot(token, intents=xq.Intents.GUILD_MESSAGES)
client = arc.GatewayClient(bot)
```

`arc.RESTClient` доступен для приложений, работающих только по HTTP.

## Слэш-команды

```python
@client.include
@arc.slash_command("echo", "Repeat text")
async def echo(
    ctx: arc.GatewayContext,
    text: arc.Option[str, arc.StrParams("Text to repeat")],
    times: arc.Option[int, arc.IntParams("How many times", min=1, max=5)] = 1,
) -> None:
    await ctx.respond(text * times)
```

Опции объявляются как `arc.Option[type, arc.<Type>Params(...)]`. Описание, ограничения,
варианты выбора и колбэк автодополнения находятся в объекте params, а тип аргумента
определяет тип опции Discord. Поддерживаемые типы: `str`, `int`, `float`, `bool`,
`xuanqiao.User`, `xuanqiao.Member`, `xuanqiao.Role`, `xuanqiao.Channel`,
`xuanqiao.Attachment`, упоминаемые сущности, цвета и эмодзи.

Опции каналов можно ограничить, указав конкретный тип канала, например
`arc.Option[xuanqiao.GuildVoiceChannel, arc.ChannelParams("Voice channel")]`.

## Группы и подкоманды

```python
group = client.include_slash_group("config", "Configuration")


@group.include
@arc.slash_subcommand("show", "Show configuration")
async def show(ctx: arc.GatewayContext) -> None: ...


@group.include
@arc.slash_subcommand("set", "Set a value")
async def set_value(
    ctx: arc.GatewayContext,
    key: arc.Option[str, arc.StrParams("Key")],
    value: arc.Option[str, arc.StrParams("Value")],
) -> None: ...
```

## Автодополнение

Колбэки автодополнения передаются опции через `autocomplete_with` и возвращают варианты;
ответ отправляет клиент.

```python
def fruit_autocomplete(ctx: arc.AutocompleteData) -> dict[str, str]:
    return {"Apple": "apple", "Banana": "banana"}


@client.include
@arc.slash_command("fruit", "Pick a fruit")
async def fruit(
    ctx: arc.GatewayContext,
    value: arc.Option[str, arc.StrParams("Fruit", autocomplete_with=fruit_autocomplete)],
) -> None:
    await ctx.respond(f"You picked **{value}**.")
```

## Хуки и проверки

- `arc.with_hook`, `arc.with_post_hook`
- `arc.guild_only`, `arc.dm_only`, `arc.owner_only`
- `arc.bot_has_permissions`, `arc.invoker_has_permissions`
- `arc.global_limiter`, `arc.guild_limiter`, `arc.channel_limiter`
- пользовательские обработчики ошибок через `@command.set_error_handler`

Хуки — это асинхронные генераторы; они могут вернуть `arc.HookResult(abort=True)`, чтобы
остановить выполнение.

## Внедрение зависимостей

```python
class Database:
    ...


@client.include
@arc.slash_command("profile", "Show profile")
async def profile(ctx: arc.GatewayContext, db: Database = arc.inject()) -> None:
    ...
```

`client.set_type_dependency(Database, database)` регистрирует зависимость. Переопределения
в рамках области действия доступны через `arc.InjectorOverridingContext`.

## Плагины и расширения

Плагины наследуют `arc.GatewayPlugin` / `arc.RESTPlugin`. Расширения — это модули Python
с загрузчиком, зарегистрированным через `@arc.loader`; `@arc.unloader` необязателен и нужен
только для очистки, которую XuanQiao не может вывести сам:

```python
# extensions/admin.py
from xuanqiao import arc

plugin = arc.GatewayPlugin("admin")


@plugin.include
@arc.slash_command("ban", "Ban a member")
async def ban(ctx: arc.GatewayContext) -> None: ...


@arc.loader
def load(client: arc.GatewayClient) -> None:
    client.add_plugin(plugin)
```

```python
client.load_extension("extensions.admin")   # or load_extensions_from("extensions")
client.reload_extension("extensions.admin") # manual reload
```

Перезагрузка удаляет всё, что зарегистрировал предыдущий загрузчик (плагины, команды,
слушатели, подписки, зависимости по типам и задачи), поэтому unloader не требуется.
О файловом наблюдателе, CLI и ограничениях см.
[горячую перезагрузку](../development/hot-reload.md).

## Обработка ошибок

`arc.CommandErrorEvent` диспатчится вместе с исключением и контекстом. Обработчик по
умолчанию логирует событие и позволяет исключению распространяться дальше; установите
собственный обработчик на клиенте или конкретной команде, чтобы отвечать корректно.
