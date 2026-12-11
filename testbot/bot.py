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
import asyncio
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
from xuanqiao.voice.audio import AudioSink
from xuanqiao.voice.audio import WavFileSource
from xuanqiao.voice.audio import opus_available
from xuanqiao.voice.dave import davey_available
from xuanqiao.voice.dave import libdave_available
from testbot import transcribe as stt

_HERE = pathlib.Path(__file__).resolve().parent
dotenv.load_dotenv(_HERE / ".env")


def _configure_native_libs() -> None:
    """Point codec environment variables at ``vendor/`` when not already set.

    The native libraries are loaded lazily on first use, so setting the
    environment here (after ``.env`` is read) is early enough. An explicit value
    from ``.env`` or the process environment always takes priority.
    """
    vendor = _HERE / "vendor"
    for variable, names in (
        ("XUANQIAO_OPUS_PATH", ("opus.dll", "libopus.dll", "libopus.so", "libopus.dylib")),
        ("LIBDAVE_PATH", ("libdave.dll", "libdave.so", "libdave.dylib")),
    ):
        if os.environ.get(variable):
            continue
        for name in names:
            candidate = vendor / name
            if candidate.is_file():
                os.environ[variable] = str(candidate)
                break


_configure_native_libs()

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
TOKEN = os.environ.get("DISCORD_TOKEN", "").strip()
GUILD_ID = os.environ.get("GUILD_ID", "").strip()
ENABLE_MESSAGE_CONTENT = os.environ.get("ENABLE_MESSAGE_CONTENT", "false").lower() in {"1", "true", "yes", "on"}
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "small").strip() or "small"
WHISPER_DEVICE = os.environ.get("WHISPER_DEVICE", "cpu").strip() or "cpu"
WHISPER_COMPUTE_TYPE = os.environ.get("WHISPER_COMPUTE_TYPE", "int8").strip() or "int8"
WHISPER_LANGUAGE = os.environ.get("WHISPER_LANGUAGE", "").strip() or None

logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)-8s %(name)s: %(message)s", datefmt="%H:%M:%S")
_LOGGER = logging.getLogger("testbot")


def _env(*names: str) -> str:
    """Return the first set environment variable among ``names``."""
    for name in names:
        value = os.environ.get(name)
        if value is not None:
            return value.strip()
    return ""


def _parse_snowflakes(raw: str) -> frozenset[xq.Snowflake]:
    """Parse a comma, semicolon or whitespace separated list of IDs.

    Empty entries (including the trailing comma produced by many editors) are
    ignored. Invalid values are logged and skipped.
    """
    ids: set[xq.Snowflake] = set()
    for chunk in raw.replace(";", ",").replace(" ", ",").split(","):
        value = chunk.strip()
        if not value:
            continue
        try:
            ids.add(xq.Snowflake(int(value)))
        except ValueError:
            _LOGGER.warning("ignoring invalid snowflake in OWNER_IDs: %r", value)
    return frozenset(ids)


# Accept the common spellings so the file works regardless of editor casing.
OWNER_IDS = _parse_snowflakes(_env("OWNER_IDs", "OWNER_IDS", "owner_ids"))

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
    if OWNER_IDS:
        lines.append(f"**Configured owner:** {_is_owner(ctx)}")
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
# Owner commands
# --------------------------------------------------------------------------- #


def _is_owner(ctx: arc.GatewayContext) -> bool:
    """Whether the invoker is a configured or application owner."""
    return ctx.user.id in OWNER_IDS or ctx.user.id in ctx.client.owner_ids


def _owner_only(ctx: arc.GatewayContext) -> arc.HookResult:
    """Pre-execution hook restricting a command to owners."""
    if not _is_owner(ctx):
        message = "This command is restricted to the bot owners."
        raise arc.NotOwnerError(message)
    return arc.HookResult()


@client.include
@arc.with_hook(_owner_only)
@arc.slash_command("debug", "Show framework and runtime diagnostics (owners only).")
async def debug(ctx: arc.GatewayContext) -> None:
    """Show versions, cache, voice and native backend status."""
    me = bot.get_me()
    lines = [
        f"**XuanQiao:** `{xq.__version__}`",
        f"**Arc:** `{arc.__version__}`",
        f"**Bot ID:** `{me.id if me is not None else 'unknown'}`",
        f"**Shards:** `{len(bot.shards)}`",
        f"**Heartbeat:** `{bot.heartbeat_latency * 1_000:.0f} ms`",
        f"**Cached guilds:** `{len(bot.cache.get_guilds_view())}`",
        f"**Voice connections:** `{len(bot.voice.connections)}`",
        f"**Owners from env:** `{len(OWNER_IDS)}`",
        f"**Opus available:** `{opus_available()}`",
        f"**libdave available:** `{libdave_available()}`",
        f"**davey available:** `{davey_available()}`",
        f"**faster-whisper available:** `{stt.faster_whisper_available()}` (`{WHISPER_MODEL}`)",
    ]
    await ctx.respond("\n".join(lines), flags=xq.MessageFlag.EPHEMERAL)


# --------------------------------------------------------------------------- #
# Voice commands
# --------------------------------------------------------------------------- #


async def _join_voice(ctx: arc.GatewayContext, guild_id: xq.Snowflake, channel_id: xq.Snowflake) -> None:
    """Connect to ``channel_id`` and report the negotiated transport."""
    connection = await bot.voice.connect(guild_id, channel_id)
    await ctx.respond(
        f"Connected to <#{channel_id}>.\n"
        f"**Transport:** `{connection.mode or 'unknown'}`\n"
        f"**DAVE protocol:** `{connection.dave_protocol_version}`"
    )


@client.include
@arc.slash_command("join", "Join a voice channel.")
async def join(
    ctx: arc.GatewayContext,
    channel: arc.Option[xq.GuildVoiceChannel | None, arc.ChannelParams("Voice channel; defaults to yours.")] = None,
) -> None:
    """Join a voice channel, or the invoker's current channel."""
    guild_id = ctx.guild_id
    if guild_id is None:
        await ctx.respond("This command only works in a server.", flags=xq.MessageFlag.EPHEMERAL)
        return

    if guild_id in bot.voice.connections:
        await ctx.respond(
            f"Already connected to <#{bot.voice.connections[guild_id].channel_id}>.", flags=xq.MessageFlag.EPHEMERAL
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
        await _join_voice(ctx, guild_id, channel_id)
    except Exception as exc:
        _LOGGER.exception("failed to join voice channel %s", channel_id)
        await ctx.respond(
            f"Could not join <#{channel_id}>: `{type(exc).__name__}: {exc}`", flags=xq.MessageFlag.EPHEMERAL
        )


@client.include
@arc.slash_command("leave", "Leave the voice channel.")
async def leave(ctx: arc.GatewayContext) -> None:
    """Disconnect the bot from voice in this guild."""
    guild_id = ctx.guild_id
    if guild_id is None or guild_id not in bot.voice.connections:
        await ctx.respond("I am not connected to voice here.", flags=xq.MessageFlag.EPHEMERAL)
        return

    await bot.voice.disconnect(guild_id)
    await ctx.respond("Disconnected.")


@client.include
@arc.slash_command("vcinfo", "Show the voice connection state.")
async def vcinfo(ctx: arc.GatewayContext) -> None:
    """Show transport, DAVE, latency and participant information."""
    guild_id = ctx.guild_id
    connection = bot.voice.connections.get(guild_id) if guild_id is not None else None
    if connection is None:
        await ctx.respond("No active voice connection in this server.", flags=xq.MessageFlag.EPHEMERAL)
        return

    latency = connection.latency
    udp_latency = connection.udp_latency
    lines = [
        f"**Channel:** <#{connection.channel_id}>",
        f"**Transport:** `{connection.mode or 'unknown'}`",
        f"**DAVE protocol:** `{connection.dave_protocol_version}`",
        f"**Privacy code:** `{connection.privacy_code or 'unavailable'}`",
        f"**SSRC:** `{connection.ssrc}`",
        f"**Gateway latency:** `{latency * 1_000:.0f} ms`" if latency is not None else "**Gateway latency:** `n/a`",
        f"**UDP latency:** `{udp_latency * 1_000:.0f} ms`" if udp_latency is not None else "**UDP latency:** `n/a`",
        f"**Participants:** `{len(connection.participants)}`",
        f"**Playing:** `{connection.is_playing}`",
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


#: ITU Morse code for the characters the bot accepts.
_MORSE_CODE: dict[str, str] = {
    "a": ".-",
    "b": "-...",
    "c": "-.-.",
    "d": "-..",
    "e": ".",
    "f": "..-.",
    "g": "--.",
    "h": "....",
    "i": "..",
    "j": ".---",
    "k": "-.-",
    "l": ".-..",
    "m": "--",
    "n": "-.",
    "o": "---",
    "p": ".--.",
    "q": "--.-",
    "r": ".-.",
    "s": "...",
    "t": "-",
    "u": "..-",
    "v": "...-",
    "w": ".--",
    "x": "-..-",
    "y": "-.--",
    "z": "--..",
    "0": "-----",
    "1": ".----",
    "2": "..---",
    "3": "...--",
    "4": "....-",
    "5": ".....",
    "6": "-....",
    "7": "--...",
    "8": "---..",
    "9": "----.",
    ".": ".-.-.-",
    ",": "--..--",
    "?": "..--..",
    "'": ".----.",
    "!": "-.-.--",
    "/": "-..-.",
    "(": "-.--.",
    ")": "-.--.-",
    "&": ".-...",
    ":": "---...",
    ";": "-.-.-.",
    "=": "-...-",
    "+": ".-.-.",
    "-": "-....-",
    "_": "..--.-",
    '"': ".-..-.",
    "$": "...-..-",
    "@": ".--.-.",
}

#: PARIS standard: one dot lasts ``1200 / wpm`` milliseconds.
_MORSE_UNIT_MS = 1200.0
#: Refuse patterns that would keep the channel busy for longer than this.
_MORSE_MAX_SECONDS = 30.0


def _morse_pattern(text: str) -> str:
    """Return a Morse pattern for ``text``.

    Input made only of dots, dashes and slashes is treated as an already
    encoded pattern; anything else is encoded from text. Letters are separated
    by one space and words by ``/``.
    """
    stripped = " ".join(text.split())
    if not stripped:
        msg = "the pattern is empty"
        raise ValueError(msg)
    if all(char in ".-/ " for char in stripped) and any(char in ".-" for char in stripped):
        return stripped

    words: list[str] = []
    for word in stripped.split(" "):
        codes: list[str] = []
        for char in word.lower():
            code = _MORSE_CODE.get(char)
            if code is None:
                msg = f"no Morse code for {char!r}"
                raise ValueError(msg)
            codes.append(code)
        words.append(" ".join(codes))
    return " / ".join(words)


def _morse_segments(pattern: str, unit_ms: float) -> list[tuple[bool, float]]:
    """Turn a Morse pattern into ``(is_tone, duration_ms)`` segments."""
    segments: list[tuple[bool, float]] = []
    words = pattern.split("/")
    for word_index, word in enumerate(words):
        letters = word.split()
        for letter_index, code in enumerate(letters):
            for symbol_index, symbol in enumerate(code):
                if symbol == ".":
                    duration = unit_ms
                elif symbol == "-":
                    duration = 3 * unit_ms
                else:
                    msg = f"invalid Morse symbol {symbol!r}"
                    raise ValueError(msg)
                segments.append((True, duration))
                if symbol_index != len(code) - 1:
                    segments.append((False, unit_ms))
            if letter_index != len(letters) - 1:
                segments.append((False, 3 * unit_ms))
        if word_index != len(words) - 1:
            segments.append((False, 7 * unit_ms))

    if not any(is_tone for is_tone, _ in segments):
        msg = "the pattern has no dots or dashes"
        raise ValueError(msg)
    return segments


def _write_morse(path: pathlib.Path, segments: list[tuple[bool, float]], frequency: float = 600.0) -> None:
    """Write Morse segments as a mono 48 kHz 16-bit WAV file."""
    sample_rate = 48_000
    amplitude = int(0.2 * 32767)
    samples = array.array("h")
    for is_tone, duration_ms in segments:
        count = round(sample_rate * duration_ms / 1000.0)
        if is_tone:
            samples.extend(
                int(amplitude * math.sin(2 * math.pi * frequency * index / sample_rate)) for index in range(count)
            )
        else:
            samples.extend([0] * count)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(samples.tobytes())


@client.include
@arc.slash_command("tone", "Play a test tone or Morse code in the current voice channel.")
async def tone(
    ctx: arc.GatewayContext,
    seconds: arc.Option[float, arc.FloatParams("Plain tone duration in seconds", min=0.5, max=5.0)] = 1.5,
    morse: arc.Option[
        str | None,
        arc.StrParams(
            "Text to send in Morse, or a pattern like ... --- ... (overrides duration)", min_length=1, max_length=64
        ),
    ] = None,
    wpm: arc.Option[int, arc.IntParams("Morse speed in words per minute", min=5, max=40)] = 15,
) -> None:
    """Play a generated sine tone, or send text in Morse code."""
    guild_id = ctx.guild_id
    connection = bot.voice.connections.get(guild_id) if guild_id is not None else None
    if connection is None:
        await ctx.respond("Use `/join` first.", flags=xq.MessageFlag.EPHEMERAL)
        return

    if not opus_available():
        await ctx.respond(
            "libopus is not available. Put `opus.dll` (or `libopus.so`) in `testbot/vendor/` "
            "or set `XUANQIAO_OPUS_PATH` to the shared library path.",
            flags=xq.MessageFlag.EPHEMERAL,
        )
        return

    pattern = ""
    segments: list[tuple[bool, float]] | None = None
    duration = 0.0
    if morse is not None:
        try:
            pattern = _morse_pattern(morse)
            segments = _morse_segments(pattern, _MORSE_UNIT_MS / wpm)
        except ValueError as exc:
            await ctx.respond(f"Cannot play that Morse: {exc}", flags=xq.MessageFlag.EPHEMERAL)
            return

        duration = sum(duration_ms for _, duration_ms in segments) / 1000.0
        if duration > _MORSE_MAX_SECONDS:
            await ctx.respond(
                f"That pattern lasts `{duration:.1f}s`; keep it under `{_MORSE_MAX_SECONDS:.0f}s`.",
                flags=xq.MessageFlag.EPHEMERAL,
            )
            return

    await ctx.defer()
    with tempfile.TemporaryDirectory() as directory:
        path = pathlib.Path(directory) / "tone.wav"
        if segments is None:
            _write_tone(path, seconds)
            await connection.play(WavFileSource(path))
            await connection.wait_for_audio()
            message = f"Played a `{seconds:.1f}s` 440 Hz tone."
        else:
            _write_morse(path, segments)
            await connection.play(WavFileSource(path))
            await connection.wait_for_audio()
            preview = pattern if len(pattern) <= 80 else f"{pattern[:77]}..."
            message = f"Played Morse at `{wpm} WPM` (`{duration:.1f}s`): `{preview}`"

    await ctx.respond(message, flags=xq.MessageFlag.EPHEMERAL)


def _discord_safe(text: str) -> str:
    """Neutralise formatting and mentions in transcribed text."""
    cleaned = " ".join(text.split())
    return cleaned.replace("`", "").replace("@", "@\u200b")


@client.include
@arc.slash_command("transcribe", "Transcribe speech in the voice channel (local Whisper).")
async def transcribe(
    ctx: arc.GatewayContext, seconds: arc.Option[float, arc.FloatParams("How long to listen", min=3.0, max=30.0)] = 8.0
) -> None:
    """Capture participants and transcribe them locally.

    Only use this with the consent of everyone in the channel.
    """
    guild_id = ctx.guild_id
    connection = bot.voice.connections.get(guild_id) if guild_id is not None else None
    if connection is None:
        await ctx.respond("Use `/join` first.", flags=xq.MessageFlag.EPHEMERAL)
        return

    if not opus_available():
        await ctx.respond(
            "libopus is not available, so incoming audio cannot be decoded.", flags=xq.MessageFlag.EPHEMERAL
        )
        return

    if not stt.faster_whisper_available():
        await ctx.respond(
            "faster-whisper is not installed. Run `pip install faster-whisper` in the bot's "
            "environment and restart it.",
            flags=xq.MessageFlag.EPHEMERAL,
        )
        return

    queue: asyncio.Queue[stt.Utterance] = asyncio.Queue()
    collector = stt.SegmentCollector(queue)
    connection.add_audio_sink(collector)
    await ctx.defer()
    try:
        await asyncio.sleep(seconds)
    finally:
        connection.remove_audio_sink(collector)
        collector.flush()

    utterances: list[stt.Utterance] = []
    while not queue.empty():
        utterances.append(queue.get_nowait())

    if not utterances:
        await ctx.respond(
            f"No speech detected in `{seconds:.1f}s`. Speak while the command is running.",
            flags=xq.MessageFlag.EPHEMERAL,
        )
        return

    transcriber = stt.get_transcriber(
        model_name=WHISPER_MODEL, device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE_TYPE, language=WHISPER_LANGUAGE
    )
    await asyncio.to_thread(transcriber.warm_up)

    lines: list[str] = []
    for user_id, pcm in utterances:
        text = await asyncio.to_thread(transcriber.transcribe, pcm)
        if text:
            lines.append(f"<@{user_id}>: {_discord_safe(text)}")

    if not lines:
        await ctx.respond("Speech was detected but nothing could be transcribed.", flags=xq.MessageFlag.EPHEMERAL)
        return

    body = "\n".join(lines)
    if len(body) > 1900:
        body = body[:1897] + "..."
    await ctx.respond(body, flags=xq.MessageFlag.EPHEMERAL)


class _LevelSink(AudioSink):
    """Collect per-user frame counts and peak levels from decoded audio."""

    __slots__ = ("frames", "peak")

    def __init__(self) -> None:
        self.frames: dict[int, int] = {}
        self.peak: dict[int, int] = {}

    def write(self, user_id: int, pcm: bytes) -> None:
        """Record one decoded 20 ms frame from ``user_id``."""
        samples = array.array("h")
        samples.frombytes(pcm)
        level = max((abs(sample) for sample in samples), default=0)
        self.frames[user_id] = self.frames.get(user_id, 0) + 1
        self.peak[user_id] = max(self.peak.get(user_id, 0), level)


@client.include
@arc.slash_command("listen", "Measure decoded incoming audio for a few seconds.")
async def listen(
    ctx: arc.GatewayContext, seconds: arc.Option[float, arc.FloatParams("How long to listen", min=1.0, max=10.0)] = 3.0
) -> None:
    """Verify the receive path: RTP decrypt, DAVE decrypt and Opus decode.

    Join with a second client and speak (or run ``/tone`` from another instance)
    while this command is running.
    """
    guild_id = ctx.guild_id
    connection = bot.voice.connections.get(guild_id) if guild_id is not None else None
    if connection is None:
        await ctx.respond("Use `/join` first.", flags=xq.MessageFlag.EPHEMERAL)
        return

    if not opus_available():
        await ctx.respond(
            "libopus is not available, so incoming audio cannot be decoded. "
            "Put `opus.dll` (or `libopus.so`) in `testbot/vendor/` or set `XUANQIAO_OPUS_PATH`.",
            flags=xq.MessageFlag.EPHEMERAL,
        )
        return

    sink = _LevelSink()
    connection.add_audio_sink(sink)
    await ctx.defer()
    try:
        await asyncio.sleep(seconds)
    finally:
        connection.remove_audio_sink(sink)

    if not sink.frames:
        await ctx.respond(
            f"No decoded audio in `{seconds:.1f}s`. Join with a second client and speak, "
            "or play `/tone` from another bot instance.",
            flags=xq.MessageFlag.EPHEMERAL,
        )
        return

    lines = [f"**Decoded audio over `{seconds:.1f}s`:**"]
    for user_id, frames in sorted(sink.frames.items(), key=lambda item: item[1], reverse=True):
        peak = sink.peak.get(user_id, 0)
        dbfs = 20 * math.log10(peak / 32768) if peak else -math.inf
        lines.append(f"<@{user_id}>: `{frames}` frames, peak `{dbfs:.1f} dBFS`")
    await ctx.respond("\n".join(lines), flags=xq.MessageFlag.EPHEMERAL)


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
    if isinstance(exc, arc.HookAbortError):
        if ctx.is_valid:
            await ctx.respond(str(exc), flags=xq.MessageFlag.EPHEMERAL)
        return

    _LOGGER.error("command failed: %s", exc, exc_info=exc)
    if not ctx.is_valid:
        return
    try:
        await ctx.respond(f"Command failed: `{type(exc).__name__}: {exc}`"[:1900], flags=xq.MessageFlag.EPHEMERAL)
    except Exception:
        _LOGGER.exception("could not report the command error")


if __name__ == "__main__":
    bot.run()
