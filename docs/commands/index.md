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
    text: arc.StrParams["Text to repeat"],
    times: arc.IntParams["How many times", min_value=1, max_value=5] = 1,
) -> None:
    await ctx.respond(text * times)
```

Options are inferred from annotations and `Annotated` metadata. Supported types:
`str`, `int`, `float`, `bool`, `discord.User`, `discord.Member`, `discord.Role`,
`discord.Channel`, `discord.Attachment`, mentionables, colours and emoji.

## Groups and subcommands

```python
@client.include
@arc.slash_group("config", "Configuration", parent=None)
class Config(arc.SlashGroup):
    @arc.slash_subcommand("show", "Show configuration")
    async def show(self, ctx: arc.GatewayContext) -> None: ...

    @arc.slash_subcommand("set", "Set a value")
    async def set(self, ctx: arc.GatewayContext, key: str, value: str) -> None: ...
```

## Autocomplete

```python
@arc.slash_command("fruit", "Pick a fruit")
async def fruit(
    ctx: arc.GatewayContext,
    value: arc.StrParams["Fruit", autocomplete=True],
) -> None: ...


@fruit.autocomplete("value")
async def fruit_autocomplete(ctx: arc.AutocompleteData) -> None:
    await ctx.respond([arc.AutocompleteChoiceBuilder("Apple", "apple")])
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

Plugins subclass `arc.GatewayPlugin` / `arc.RESTPlugin`; extensions are Python modules
with `load`/`unload` functions. Both support hot reload:

```python
client.load_extension("my_bot.extensions.admin")
```

## Error handling

`arc.CommandErrorEvent` is dispatched with the exception and context. The default
handler logs and lets the exception propagate; set a custom handler on the client or a
specific command to respond gracefully.
