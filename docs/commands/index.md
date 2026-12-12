# Commands

Arc is available as `xuanqiao.arc`. It shares the XuanQiao model layer, event
system and interaction response builders.

## Clients

```python
import xuanqiao as xq
import xuanqiao.arc as arc

bot = xq.GatewayBot(token, intents=xq.Intents.GUILD_MESSAGES)
client = arc.GatewayClient(bot)
```

`arc.RESTClient` is available for HTTP-only applications.

## Slash commands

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

Options are declared as `arc.Option[type, arc.<Type>Params(...)]`. The description,
limits, choices and autocomplete callback live in the params object, while the
argument type controls the Discord option type. Supported types: `str`, `int`,
`float`, `bool`, `xuanqiao.User`, `xuanqiao.Member`, `xuanqiao.Role`,
`xuanqiao.Channel`, `xuanqiao.Attachment`, mentionables, colours and emoji.

Channel options can be restricted by annotating a concrete channel type, for
example `arc.Option[xuanqiao.GuildVoiceChannel, arc.ChannelParams("Voice channel")]`.

## Groups and subcommands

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

## Autocomplete

Autocomplete callbacks are passed to the option via `autocomplete_with` and
return choices; the client sends the response.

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

## Hooks and checks

- `arc.with_hook`, `arc.with_post_hook`
- `arc.guild_only`, `arc.dm_only`, `arc.owner_only`
- `arc.bot_has_permissions`, `arc.invoker_has_permissions`
- `arc.global_limiter`, `arc.guild_limiter`, `arc.channel_limiter`
- custom error handlers with `@command.set_error_handler`

Hooks are async generators and may return `arc.HookResult(abort=True)` to stop
execution.

## Dependency injection

```python
class Database:
    ...


@client.include
@arc.slash_command("profile", "Show profile")
async def profile(ctx: arc.GatewayContext, db: Database = arc.inject()) -> None:
    ...
```

`client.set_type_dependency(Database, database)` registers a dependency. Scoped
overrides are available through `arc.InjectorOverridingContext`.

## Plugins and extensions

Plugins subclass `arc.GatewayPlugin` / `arc.RESTPlugin`. Extensions are Python modules
with a loader registered by `@arc.loader`; `@arc.unloader` is optional and only needed for
cleanup that XuanQiao cannot infer:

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

Reloading removes everything the previous loader registered (plugins, commands,
listeners, subscriptions, type dependencies and tasks), so an unloader is not required.
See [Hot reload](../development/hot-reload.md) for the file watcher, CLI and limitations.

## Error handling

`arc.CommandErrorEvent` is dispatched with the exception and context. The default
handler logs and lets the exception propagate; set a custom handler on the client or a
specific command to respond gracefully.
