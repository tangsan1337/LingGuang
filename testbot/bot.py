# Copyright (c) 2026-present, TangSan
# SPDX-License-Identifier: MIT
"""XuanQiao test bot.

A small bot used to exercise the framework end to end: slash commands, gateway
events, the cache and the voice subsystem.

The token is read from ``.env`` next to this file.  Copy ``.env.example`` to
``.env`` and fill in ``DISCORD_TOKEN`` before running::

    python testbot/bot.py
"""

from __future__ import annotations

import array
import datetime
import logging
import math
import os
import pathlib
import tempfile
import wave

import dotenv

import xuanqiao as xq
from xuanqiao import arc
from xuanqiao.voice.audio import WavFileSource

_HERE = pathlib.Path(__file__).resolve().parent
dotenv.load_dotenv(_HERE / ".env")

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
TOKEN = os.environ.get("DISCORD_TOKEN", "").strip()
GUILD_ID = os.environ.get("GUILD_ID", "").strip()
ENABLE_MESSAGE_CONTENT = os.environ.get("ENABLE_MESSAGE_CONTENT", "false").lower() in {"1", "true", "yes", "on"}

logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)-8s %(name)s: %(message)s", datefmt="%H:%M:%S")
_LOGGER = logging.getLogger("testbot")

if not TOKEN:
    message = f"DISCORD_TOKEN is not set.\nCopy {_HERE / '.env.example'} to {_HERE / '.env'} and add your bot token."
    raise SystemExit(message)

intents = xq.Intents.GUILDS | xq.Intents.GUILD_VOICE_STATES
if ENABLE_MESSAGE_CONTENT:
    # Message content is a privileged intent. Enable it in the Developer Portal
    # before turning this on.
    intents |= xq.Intents.GUILD_MESSAGES | xq.Intents.MESSAGE_CONTENT

bot = xq.GatewayBot(TOKEN, intents=intents, logs=LOG_LEVEL)
client = arc.GatewayClient(
    bot,
    # A guild ID syncs commands instantly; without it commands are global and
    # may take up to an hour to appear.
    default_enabled_guilds=[xq.Snowflake(GUILD_ID)] if GUILD_ID else [],
)

# --------------------------------------------------------------------------- #
# Basic commands
# --------------------------------------------------------------------------- #


@client.include
@arc.slash_command("ping", "Check the gateway latency.")
async def ping(ctx: arc.GatewayContext) -> None:
    """Report the current gateway heartbeat latency."""
    await ctx.respond(f"Pong! `{bot.heartbeat_latency * 1_000:.0f} ms`")


@client.include
@arc.slash_command("echo", "Repeat text back.")
async def echo(
    ctx: arc.GatewayContext,
    text: arc.Option[str, arc.StrParams("Text to repeat")],
    times: arc.Option[int, arc.IntParams("How many times", min=1, max=5)] = 1,
) -> None:
    """Echo ``text`` a number of times."""
    await ctx.respond("\n".join([text] * times))


@client.include
@arc.slash_command("whoami", "Show information about you.")
async def whoami(ctx: arc.GatewayContext) -> None:
    """Show the invoker and their member data."""
    lines = [f"**User:** {ctx.user} (`{ctx.user.id}`)", f"**Bot:** {ctx.user.is_bot}"]
    if ctx.member is not None:
        lines.append(f"**Nickname:** {ctx.member.nickname or '—'}")
        lines.append(f"**Joined:** {ctx.member.joined_at:%Y-%m-%d %H:%M} UTC")
        lines.append(f"**Permissions:** `{ctx.member.permissions}`")
    await ctx.respond("\n".join(lines), flags=xq.MessageFlag.EPHEMERAL)


@client.include
@arc.slash_command("serverinfo", "Show information about this server.")
async def serverinfo(ctx: arc.GatewayContext) -> None:
    """Show guild data from the cache, falling back to REST."""
    if ctx.guild_id is None:
        await ctx.respond("This command only works in a server.", flags=xq.MessageFlag.EPHEMERAL)
        return

    guild = ctx.get_guild()
    if guild is None:
        guild = await ctx.client.rest.fetch_guild(ctx.guild_id)

    created = guild.created_at.astimezone(datetime.UTC)
    lines = [
        f"**Name:** {guild.name}",
        f"**ID:** `{guild.id}`",
        f"**Owner:** `{guild.owner_id}`",
        f"**Created:** {created:%Y-%m-%d %H:%M} UTC",
    ]
    member_count = getattr(guild, "member_count", None)
    if member_count is not None:
        lines.append(f"**Members (cached):** {member_count}")
    await ctx.respond("\n".join(lines))


# --------------------------------------------------------------------------- #
# Voice commands
# --------------------------------------------------------------------------- #


async def _join_voice(ctx: arc.GatewayContext, channel_id: xq.Snowflake) -> None:
    """Connect to ``channel_id`` and report the negotiated transport."""
    connection = await bot.voice.connect(ctx.guild_id, channel_id)
    dave = getattr(connection, "dave_protocol_version", 0)
    await ctx.respond(
        f"Connected to <#{channel_id}>.\n"
        f"**Transport:** `{getattr(connection, 'mode', None) or 'unknown'}`\n"
        f"**DAVE protocol:** `{dave}`"
    )


@client.include
@arc.slash_command("join", "Join a voice channel.")
async def join(
    ctx: arc.GatewayContext,
    channel: arc.Option[xq.GuildVoiceChannel | None, arc.ChannelParams("Voice channel; defaults to yours.")] = None,
) -> None:
    """Join a voice channel, or the invoker's current channel."""
    if ctx.guild_id is None:
        await ctx.respond("This command only works in a server.", flags=xq.MessageFlag.EPHEMERAL)
        return

    if ctx.guild_id in bot.voice.connections:
        await ctx.respond(
            f"Already connected to <#{bot.voice.connections[ctx.guild_id].channel_id}>.", flags=xq.MessageFlag.EPHEMERAL
        )
        return

    channel_id = channel.id if channel is not None else None
    if channel_id is None:
        guild = ctx.get_guild()
        state = guild.get_voice_state(ctx.user.id) if guild is not None else None
        if state is None or state.channel_id is None:
            await ctx.respond(
                "Join a voice channel first, or pass the `channel` option.", flags=xq.MessageFlag.EPHEMERAL
            )
            return
        channel_id = state.channel_id

    try:
        await _join_voice(ctx, channel_id)
    except Exception as exc:
        _LOGGER.exception("failed to join voice channel %s", channel_id)
        await ctx.respond(
            f"Could not join <#{channel_id}>: `{type(exc).__name__}: {exc}`", flags=xq.MessageFlag.EPHEMERAL
        )


@client.include
@arc.slash_command("leave", "Leave the voice channel.")
async def leave(ctx: arc.GatewayContext) -> None:
    """Disconnect the bot from voice in this guild."""
    if ctx.guild_id is None or ctx.guild_id not in bot.voice.connections:
        await ctx.respond("I am not connected to voice here.", flags=xq.MessageFlag.EPHEMERAL)
        return

    await bot.voice.disconnect(ctx.guild_id)
    await ctx.respond("Disconnected.")


@client.include
@arc.slash_command("vcinfo", "Show the voice connection state.")
async def vcinfo(ctx: arc.GatewayContext) -> None:
    """Show transport, DAVE, latency and participant information."""
    connection = bot.voice.connections.get(ctx.guild_id) if ctx.guild_id is not None else None
    if connection is None:
        await ctx.respond("No active voice connection in this server.", flags=xq.MessageFlag.EPHEMERAL)
        return

    participants = getattr(connection, "participants", {})
    latency = getattr(connection, "latency", None)
    udp_latency = getattr(connection, "udp_latency", None)
    lines = [
        f"**Channel:** <#{connection.channel_id}>",
        f"**Transport:** `{getattr(connection, 'mode', None) or 'unknown'}`",
        f"**DAVE protocol:** `{getattr(connection, 'dave_protocol_version', 0)}`",
        f"**Privacy code:** `{getattr(connection, 'privacy_code', None) or 'unavailable'}`",
        f"**SSRC:** `{getattr(connection, 'ssrc', None)}`",
        f"**Gateway latency:** `{latency * 1_000:.0f} ms`" if latency is not None else "**Gateway latency:** `n/a`",
        f"**UDP latency:** `{udp_latency * 1_000:.0f} ms`" if udp_latency is not None else "**UDP latency:** `n/a`",
        f"**Participants:** `{len(participants)}`",
        f"**Playing:** `{getattr(connection, 'is_playing', False)}`",
    ]
    await ctx.respond("\n".join(lines), flags=xq.MessageFlag.EPHEMERAL)


def _write_tone(path: pathlib.Path, seconds: float, frequency: float = 440.0) -> None:
    """Write a mono 48 kHz 16-bit sine wave to ``path``."""
    sample_rate = 48_000
    amplitude = int(0.2 * 32767)
    samples = array.array(
        "h",
        (
            int(amplitude * math.sin(2 * math.pi * frequency * index / sample_rate))
            for index in range(int(seconds * sample_rate))
        ),
    )
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(samples.tobytes())


@client.include
@arc.slash_command("tone", "Play a test tone in the current voice channel.")
async def tone(
    ctx: arc.GatewayContext, seconds: arc.Option[float, arc.FloatParams("Duration in seconds", min=0.5, max=5.0)] = 1.5
) -> None:
    """Play a generated sine tone to verify the audio path end to end."""
    connection = bot.voice.connections.get(ctx.guild_id) if ctx.guild_id is not None else None
    if connection is None:
        await ctx.respond("Use `/join` first.", flags=xq.MessageFlag.EPHEMERAL)
        return

    await ctx.defer()
    with tempfile.TemporaryDirectory() as directory:
        path = pathlib.Path(directory) / "tone.wav"
        _write_tone(path, seconds)
        await connection.play(WavFileSource(path))
        await connection.wait_for_audio()

    await ctx.respond(f"Played a `{seconds:.1f}s` 440 Hz tone.", flags=xq.MessageFlag.EPHEMERAL)


# --------------------------------------------------------------------------- #
# Events and error handling
# --------------------------------------------------------------------------- #


@bot.listen()
async def on_started(_: xq.StartedEvent) -> None:
    """Log the connected identity once the gateway is ready."""
    me = bot.get_me()
    _LOGGER.info("logged in as %s (%s)", me, me.id if me is not None else "?")
    _LOGGER.info("serving %d guild(s)", len(bot.cache.get_guilds_view()))


@bot.listen()
async def on_voice_state(event: xq.VoiceStateUpdateEvent) -> None:
    """Log voice state changes for easier debugging."""
    _LOGGER.info(
        "voice state: guild=%s user=%s channel=%s", event.state.guild_id, event.state.user_id, event.state.channel_id
    )


if ENABLE_MESSAGE_CONTENT:

    @bot.listen()
    async def on_message(event: xq.MessageCreateEvent) -> None:
        """Minimal prefix command for testing message content."""
        if not event.is_human:
            return
        if event.content == "!ping":
            await event.message.respond(f"Pong! `{bot.heartbeat_latency * 1_000:.0f} ms`")


@client.set_error_handler
async def on_command_error(ctx: arc.GatewayContext, exc: Exception) -> None:
    """Report command failures to the invoker instead of silently logging."""
    _LOGGER.error("command failed: %s", exc, exc_info=exc)
    if not ctx.is_valid:
        return
    try:
        await ctx.respond(f"Command failed: `{type(exc).__name__}: {exc}`"[:1900], flags=xq.MessageFlag.EPHEMERAL)
    except Exception:
        _LOGGER.exception("could not report the command error")


if __name__ == "__main__":
    bot.run()
