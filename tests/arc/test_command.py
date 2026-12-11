import datetime
import typing as t

import xuanqiao
import pytest
from xuanqiao.users import UserImpl
from mock_client import MockClient, MockContext, MockPlugin

from xuanqiao import arc

client = MockClient(xuanqiao.GatewayBot(token="MzA4MjkzNjAzNTMxMjkyNjcy.DN9r_A.amogus", banner=None))


@pytest.fixture
def app() -> xuanqiao.GatewayBot:
    return build_app()


def build_app() -> xuanqiao.GatewayBot:
    return xuanqiao.GatewayBot(token="MzA4MjkzNjAzNTMxMjkyNjcy.DN9r_A.amogus", banner=None)


def build_user(app: xuanqiao.GatewayBot, id: xuanqiao.Snowflakeish = 123456789) -> xuanqiao.User:
    return UserImpl(
        app=app,
        id=xuanqiao.Snowflake(id),
        primary_guild=None,
        avatar_hash=None,
        banner_hash=None,
        global_name="Padoru",
        accent_color=None,
        flags=xuanqiao.UserFlag.NONE,
        avatar_decoration=None,
        discriminator="1234",
        is_bot=False,
        is_system=False,
        username="Padoru",
    )


def build_member(
    app: xuanqiao.GatewayBot,
    id: xuanqiao.Snowflakeish = 123456789,
    *,
    role_ids: list[xuanqiao.Snowflake] | None = None,
    permissions: xuanqiao.Permissions | None = None,
) -> xuanqiao.InteractionMember:
    return xuanqiao.InteractionMember(
        guild_id=xuanqiao.Snowflake(123456789),
        is_deaf=xuanqiao.UNDEFINED,
        is_mute=xuanqiao.UNDEFINED,
        is_pending=False,
        nickname=None,
        raw_communication_disabled_until=None,
        role_ids=role_ids or [],
        guild_avatar_decoration=None,
        guild_banner_hash=None,
        guild_avatar_hash=None,
        joined_at=datetime.datetime(2021, 1, 1, 0, 0, 0, tzinfo=datetime.timezone.utc),
        permissions=permissions or xuanqiao.Permissions.NONE,
        premium_since=None,
        user=build_user(app, id),
        guild_flags=xuanqiao.GuildMemberFlags.NONE,
    )


def build_resolved(
    members: dict[xuanqiao.Snowflake, xuanqiao.InteractionMember] | None = None,
    roles: dict[xuanqiao.Snowflake, xuanqiao.Role] | None = None,
    channels: dict[xuanqiao.Snowflake, xuanqiao.InteractionChannel] | None = None,
    users: dict[xuanqiao.Snowflake, xuanqiao.User] | None = None,
    attachments: dict[xuanqiao.Snowflake, xuanqiao.Attachment] | None = None,
    messages: dict[xuanqiao.Snowflake, xuanqiao.Message] | None = None,
) -> xuanqiao.ResolvedOptionData:
    return xuanqiao.ResolvedOptionData(
        members=members or {},
        roles=roles or {},
        channels=channels or {},
        users=users or {},
        attachments=attachments or {},
        messages=messages or {},
    )


def build_inter(
    app: xuanqiao.GatewayBot,
    *,
    cmd_name: str,
    options: t.Sequence[xuanqiao.CommandInteractionOption] | None = None,
    resolved: xuanqiao.ResolvedOptionData | None = None,
    author_id: xuanqiao.Snowflakeish = 123456789,
    author_role_ids: list[xuanqiao.Snowflake] | None = None,
    author_perms: xuanqiao.Permissions | None = None,
) -> xuanqiao.CommandInteraction:
    parts = cmd_name.split(" ")

    match len(parts):
        case 1:
            pass
        case 2:
            options = [
                xuanqiao.CommandInteractionOption(
                    name=parts[1], type=xuanqiao.OptionType.SUB_COMMAND, value=None, options=options
                )
            ]
        case 3:
            options = [
                xuanqiao.CommandInteractionOption(
                    name=parts[1],
                    type=xuanqiao.OptionType.SUB_COMMAND_GROUP,
                    value=None,
                    options=[
                        xuanqiao.CommandInteractionOption(
                            name=parts[2], type=xuanqiao.OptionType.SUB_COMMAND, value=None, options=options
                        )
                    ],
                )
            ]
        case _:
            raise ValueError("Invalid command name")

    return xuanqiao.CommandInteraction(
        app=app,
        id=xuanqiao.Snowflake(123456789),
        application_id=xuanqiao.Snowflake(123456789),
        command_id=xuanqiao.Snowflake(123456789),
        registered_guild_id=xuanqiao.Snowflake(123456789),
        command_name=parts[0],
        command_type=xuanqiao.CommandType.SLASH,
        entitlements=[],
        app_permissions=xuanqiao.Permissions.all_permissions(),
        authorizing_integration_owners={xuanqiao.ApplicationIntegrationType.GUILD_INSTALL: xuanqiao.Snowflake(123456789)},
        context=xuanqiao.ApplicationContextType.GUILD,
        options=options or [],
        resolved=resolved,
        type=xuanqiao.InteractionType.APPLICATION_COMMAND,
        token="padoru padoru",
        attachment_size_limit=8_000_000,
        version=1,
        channel=xuanqiao.InteractionChannel(
            app=app,
            id=xuanqiao.Snowflake(123456789),
            name="test",
            type=xuanqiao.ChannelType.GUILD_TEXT,
            parent_id=None,
            permissions=xuanqiao.Permissions.all_permissions(),
            app_permissions=xuanqiao.Permissions.all_permissions(),
            thread_metadata=None,
        ),
        guild_id=xuanqiao.Snowflake(123456789),
        guild_locale="en-US",
        user=build_user(app, author_id),
        member=build_member(app, author_id, role_ids=author_role_ids or [], permissions=author_perms),
        locale="en-US",
    )


class PluginCanHandleError(Exception):
    pass


class GroupCanHandleError(Exception):
    pass


class SubgroupCanHandleError(Exception):
    pass


class CommandCanHandleError(Exception):
    pass


@client.include
@arc.slash_command("ping")
async def ping(ctx: MockContext) -> None:
    await ctx.respond("Pong!")


@client.include
@arc.with_hook(arc.owner_only)
@arc.slash_command("admin_ping")
async def ping_with_hook(ctx: MockContext) -> None:
    await ctx.respond("Pong!")


@client.include
@arc.with_hook(arc.owner_only)
@arc.slash_command("admin_ping_err")
async def ping_with_hook_err(ctx: MockContext) -> None:
    await ctx.respond("Pong!")


@ping_with_hook_err.set_error_handler
async def ping_with_hook_err_handler(ctx: MockContext, error: Exception) -> None:
    if isinstance(error, arc.NotOwnerError):
        await ctx.respond("❌ You are not the owner of the bot.")


@client.include
@arc.slash_command("sum")
async def sum(ctx: MockContext, a: arc.Option[int, arc.IntParams()], b: arc.Option[int, arc.IntParams()]) -> None:
    await ctx.respond(f"Sum: {a + b}")


plugin = MockPlugin("test")
group = plugin.include_slash_group("group")
subgroup = group.include_subgroup("subgroup")

client.add_plugin(plugin)


@subgroup.include
@arc.slash_subcommand("nested")
async def nested(ctx: MockContext) -> None:
    match ctx.author.id:
        case 1:
            raise CommandCanHandleError
        case 2:
            raise SubgroupCanHandleError
        case 3:
            raise GroupCanHandleError
        case 4:
            raise PluginCanHandleError
        case 5:
            raise Exception
        case _:
            await ctx.respond("Nested command!")


@nested.set_error_handler
async def nested_error_handler(ctx: MockContext, error: Exception) -> None:
    if isinstance(error, CommandCanHandleError):
        await ctx.respond("Command handled error")
        return
    raise error


@subgroup.set_error_handler
async def subgroup_error_handler(ctx: MockContext, error: Exception) -> None:
    if isinstance(error, SubgroupCanHandleError):
        await ctx.respond("Subgroup handled error")
        return
    raise error


@group.set_error_handler
async def group_error_handler(ctx: MockContext, error: Exception) -> None:
    if isinstance(error, GroupCanHandleError):
        await ctx.respond("Group handled error")
        return
    raise error


@plugin.set_error_handler
async def plugin_error_handler(ctx: MockContext, error: Exception) -> None:
    if isinstance(error, PluginCanHandleError):
        await ctx.respond("Plugin handled error")
        return
    raise error


@client.include
@arc.slash_command("converters")
async def converters(
    ctx: MockContext,
    user: arc.Option[xuanqiao.Member, arc.MemberParams()],
    color: arc.Option[xuanqiao.Color, arc.ColorParams()],
    emoji: arc.Option[xuanqiao.Emoji, arc.EmojiParams()],
) -> None:
    assert isinstance(user, xuanqiao.InteractionMember)
    assert isinstance(color, xuanqiao.Color)
    assert isinstance(emoji, xuanqiao.Emoji)
    await ctx.respond("All is well!")


@pytest.mark.asyncio
async def test_ping(app: xuanqiao.GatewayBot) -> None:
    response = await client.push_inter(build_inter(app, cmd_name="ping"))
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "Pong!"


@pytest.mark.asyncio
async def test_sum(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(
        app,
        cmd_name="sum",
        options=[
            xuanqiao.CommandInteractionOption(name="a", type=xuanqiao.OptionType.INTEGER, value=3, options=None),
            xuanqiao.CommandInteractionOption(name="b", type=xuanqiao.OptionType.INTEGER, value=2, options=None),
        ],
    )
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "Sum: 5"


@pytest.mark.asyncio
async def test_admin_ping(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(app, cmd_name="admin_ping")
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "Pong!"


@pytest.mark.asyncio
async def test_admin_ping_unprivileged(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(app, author_id=987654321, cmd_name="admin_ping")
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    # Unhandled error
    assert response.content == "❌ Something went wrong. Please contact the bot developer."


@pytest.mark.asyncio
async def test_admin_ping_errhandler(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(app, author_id=987654321, cmd_name="admin_ping_err")
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    # Handled error
    assert response.content == "❌ You are not the owner of the bot."


@pytest.mark.asyncio
async def test_nested_errhandler_ok(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(app, author_id=0, cmd_name="group subgroup nested")
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "Nested command!"


@pytest.mark.asyncio
async def test_nested_errhandler_cmdhandler(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(app, author_id=1, cmd_name="group subgroup nested")
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "Command handled error"


@pytest.mark.asyncio
async def test_nested_errhandler_subghandler(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(app, author_id=2, cmd_name="group subgroup nested")
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "Subgroup handled error"


@pytest.mark.asyncio
async def test_nested_errhandler_grphandler(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(app, author_id=3, cmd_name="group subgroup nested")
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "Group handled error"


@pytest.mark.asyncio
async def test_nested_errhandler_plghandler(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(app, author_id=4, cmd_name="group subgroup nested")
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "Plugin handled error"


@pytest.mark.asyncio
async def test_nested_errhandler_unhandled(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(app, author_id=5, cmd_name="group subgroup nested")
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "❌ Something went wrong. Please contact the bot developer."


@pytest.mark.asyncio
async def test_converters(app: xuanqiao.GatewayBot) -> None:
    inter = build_inter(
        app,
        cmd_name="converters",
        resolved=build_resolved(members={xuanqiao.Snowflake(123456789): build_member(app, 123456789)}),
        options=[
            xuanqiao.CommandInteractionOption(
                name="user", type=xuanqiao.OptionType.USER, value=xuanqiao.Snowflake(123456789), options=None
            ),
            xuanqiao.CommandInteractionOption(
                name="color", type=xuanqiao.OptionType.STRING, value="123 123 123", options=None
            ),
            xuanqiao.CommandInteractionOption(
                name="emoji", type=xuanqiao.OptionType.STRING, value="<:padoru:123456789>", options=None
            ),
        ],
    )
    response = await client.push_inter(inter)
    assert isinstance(response, xuanqiao.impl.InteractionMessageBuilder)
    assert response.content == "All is well!"
