import xuanqiao

from xuanqiao import arc

bot = xuanqiao.GatewayBot("MzA4MjkzNjAzNTMxMjkyNjcy.DN9r_A.amogus", banner=None)
client = arc.GatewayClient(
    bot,
    autodefer=arc.AutodeferMode.EPHEMERAL,
    default_permissions=xuanqiao.Permissions.MANAGE_GUILD,
    invocation_contexts=[xuanqiao.ApplicationContextType.GUILD],
    integration_types=[xuanqiao.ApplicationIntegrationType.GUILD_INSTALL],
)

plugin = arc.GatewayPlugin(
    "foo",
    default_permissions=xuanqiao.Permissions.NONE,
    integration_types=[xuanqiao.ApplicationIntegrationType.GUILD_INSTALL, xuanqiao.ApplicationIntegrationType.USER_INSTALL],
    invocation_contexts=[
        xuanqiao.ApplicationContextType.BOT_DM,
        xuanqiao.ApplicationContextType.GUILD,
        xuanqiao.ApplicationContextType.PRIVATE_CHANNEL,
    ],
)


@plugin.include
@arc.slash_command("foo", invocation_contexts=[xuanqiao.ApplicationContextType.GUILD])
async def foo(ctx: arc.GatewayContext) -> None:
    await ctx.respond("foo")


@plugin.include
@arc.user_command("bar")
async def bar(ctx: arc.GatewayContext, user: arc.Option[xuanqiao.User, arc.UserParams()]) -> None:
    await ctx.respond(f"bar {user.mention}")


group = plugin.include_slash_group("group", "group description", autodefer=False)


@group.include
@arc.slash_subcommand("qux")
async def qux(ctx: arc.GatewayContext) -> None:
    await ctx.respond("foo")


client.add_plugin(plugin)


@client.include
@arc.message_command("baz", autodefer=True)
async def baz(ctx: arc.GatewayContext, message: xuanqiao.Message) -> None:
    await ctx.respond(f"baz {message.author.mention}")


def test_settings_inheritance() -> None:
    assert foo.default_permissions == xuanqiao.Permissions.NONE
    assert list(foo.integration_types) == [
        xuanqiao.ApplicationIntegrationType.GUILD_INSTALL,
        xuanqiao.ApplicationIntegrationType.USER_INSTALL,
    ]
    assert list(foo.invocation_contexts) == [xuanqiao.ApplicationContextType.GUILD]
    assert foo.autodefer is arc.AutodeferMode.EPHEMERAL

    assert list(bar.integration_types) == [
        xuanqiao.ApplicationIntegrationType.GUILD_INSTALL,
        xuanqiao.ApplicationIntegrationType.USER_INSTALL,
    ]
    assert list(bar.invocation_contexts) == [
        xuanqiao.ApplicationContextType.BOT_DM,
        xuanqiao.ApplicationContextType.GUILD,
        xuanqiao.ApplicationContextType.PRIVATE_CHANNEL,
    ]
    assert bar.default_permissions == xuanqiao.Permissions.NONE
    assert bar.autodefer is arc.AutodeferMode.EPHEMERAL

    assert baz.default_permissions == xuanqiao.Permissions.MANAGE_GUILD
    assert list(baz.integration_types) == [xuanqiao.ApplicationIntegrationType.GUILD_INSTALL]
    assert list(baz.invocation_contexts) == [xuanqiao.ApplicationContextType.GUILD]
    assert baz.autodefer is arc.AutodeferMode.ON

    assert qux.autodefer is arc.AutodeferMode.OFF
