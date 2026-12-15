**English** | [Русский](README.ru.md) | [中文](README.zh.md)

# XuanQiao (玄桥)

**XuanQiao** is a modern, strictly typed, async-first Discord framework for Python.
It combines the proven Discord core of Hikari with Arc's command framework, and adds a
complete voice subsystem including Opus audio, RTP transport encryption and DAVE
end-to-end encryption.

```python
import xuanqiao as xq

bot = xq.GatewayBot("TOKEN", intents=xq.Intents.ALL_UNPRIVILEGED)


@bot.listen()
async def on_message_create(event: xq.MessageCreateEvent) -> None:
    if event.message.content == "!ping":
        await event.message.respond("pong!")


bot.run()
```

Full documentation, including the generated API reference, lives at
<https://tangsan1337.github.io/XuanQiao/> and is available in
[English](https://tangsan1337.github.io/XuanQiao/),
[Русский](https://tangsan1337.github.io/XuanQiao/ru/) and
[中文](https://tangsan1337.github.io/XuanQiao/zh/).

## Author and maintainer

**XuanQiao (玄桥)** is created and maintained by **TangSan**.

- **Author & Maintainer:** TangSan
- **GitHub:** https://github.com/tangsan1337
- **Discord:** tangsan1337
- **Telegram:** [@tangsan1337](https://t.me/tangsan1337)
- **Email:** [danya.fominix@yandex.ru](mailto:danya.fominix@yandex.ru)

## Highlights

- **Full Discord core** — REST, Gateway, sharding, caching, rate limits, interactions,
  components (including Components V2), AutoMod, scheduled events, polls, monetization,
  subscriptions, soundboard, application identity profiles (game stats), application
  emojis, invite target users and more. See [Components and modals](docs/components/index.md)
  and the standalone [`docs/components/components_builder.html`](docs/components/components_builder.html).
- **Modern command framework** — slash, message and user commands; groups and
  subcommands; typed options; autocomplete; hooks; checks; dependency injection;
  extensions and plugins. Arc is integrated as `xuanqiao.arc`.
- **Complete voice stack** — Voice Gateway v8, UDP/IP discovery, RTP, AEAD transport
  encryption (`aead_aes256_gcm_rtpsize` and `aead_xchacha20_poly1305_rtpsize`),
  Opus encode/decode, paced player, receive pipeline and reconnect handling.
- **DAVE E2EE** — Discord's mandatory end-to-end encryption for voice. XuanQiao ships
  bindings for the official `libdave` C API and a `davey` (Rust/OpenMLS) backend, and
  never silently downgrades an E2EE call to plaintext.
- **Strict typing** — Pyright `strict`, Ruff `ALL`, `py.typed`, no `Any` escape hatches
  in new code.
- **Honest coverage** — see [`API_COVERAGE.md`](API_COVERAGE.md) for a feature-by-feature
  matrix with sources and test status, and
  [`docs/audit/official-api-audit.md`](docs/audit/official-api-audit.md) for a
  reproducible comparison against the official documentation repository.

## Installation

XuanQiao is not published on PyPI. Install it from the repository:

```bash
git clone https://github.com/tangsan1337/XuanQiao.git
cd XuanQiao
python -m pip install -e ".[voice]"
```

Extras are selected on the same command line:

```bash
python -m pip install -e ".[speedups]"   # orjson, ciso8601, zstd, aiohttp speedups
python -m pip install -e ".[voice]"      # PyNaCl, cryptography, davey, opus bindings
python -m pip install -e ".[server]"     # PyNaCl for the interaction server
python -m pip install -e ".[cron]"       # croniter for cron schedules
python -m pip install -e ".[dev]"        # watchfiles for hot reload in development
```

For a non-editable install straight from git:

```bash
python -m pip install "xuanqiao[voice] @ git+https://github.com/tangsan1337/XuanQiao.git"
```

libopus is a native dependency for PCM playback and receiving. Install it through your
operating system (`libopus0` on Debian/Ubuntu, `opus` with Homebrew) or set
`XUANQIAO_OPUS_PATH` to the shared library.

For DAVE, either install `davey` (included in the `voice` extra) or point XuanQiao at
Discord's official libdave build:

```bash
export LIBDAVE_PATH=/path/to/libdave.so   # or libdave.dll / libdave.dylib
```

## Commands (Arc)

```python
import xuanqiao as xq
import xuanqiao.arc as arc

bot = xq.GatewayBot("TOKEN", intents=xq.Intents.DM_MESSAGES | xq.Intents.GUILD_MESSAGES)
client = arc.GatewayClient(bot)


@client.include
@arc.slash_command("ping", "Ping the bot")
async def ping(ctx: arc.GatewayContext) -> None:
    await ctx.respond("pong!")


client.start()
```

## Examples

Runnable bots live in [`examples/`](examples/): Arc commands, components and modals,
context menus, hooks, gateway events, polls, webhooks, scheduled events and voice
playback/receiving. See [`examples/README.md`](examples/README.md) for the full list.

## Voice

```python
import xuanqiao as xq
from xuanqiao.voice.audio import FFmpegSource

connection = await bot.voice.connect(guild, channel)

# Play a file (decoded to 48 kHz stereo PCM through ffmpeg).
await connection.play(FFmpegSource("music.ogg"))
await connection.wait_for_audio()
await connection.disconnect()
```

Receiving audio:

```python
def on_audio(user_id: int, pcm: bytes) -> None:
    ...  # 48 kHz, stereo, signed 16-bit little-endian, 20 ms per frame


connection.add_audio_sink(on_audio)
```

See [`docs/voice/`](docs/voice/) for the architecture, DAVE details and DAVE verification
codes.

## Architecture

```
xuanqiao/              Discord core (REST, gateway, cache, models, events)
xuanqiao/arc/          Command framework, DI, plugins and extensions
xuanqiao/alluka/       Vendored dependency injection engine (BSD-3-Clause)
xuanqiao/voice/        Independent voice subsystem
  gateway.py            Voice Gateway v8 control plane + DAVE signalling
  media.py              UDP/RTP media plane and DAVE frame encryption
  udp.py / rtp.py       Transport primitives
  encryption.py         AEAD transport encryption
  audio/                Opus, player, receiver and sources
  dave/                 libdave (official) and davey backends
```

The layers only communicate through small interfaces, so the gateway, media plane and
audio engine can be tested and reused independently.

## Development

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[voice]" pytest pytest-asyncio pyright ruff
.venv/Scripts/python -m pytest tests
.venv/Scripts/ruff check xuanqiao tests examples
.venv/Scripts/pyright
```

Hot reload during development:

```bash
xuanqiao dev bot.py --extensions extensions --guild-id 123456789012345678
```

See [Hot reload](docs/development/hot-reload.md) for what is reloaded and its limitations.
The [CLI reference](docs/development/cli.md) lists every `xuanqiao dev` option.

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines and the checks that
must pass before a pull request is merged.

## Attribution and licence

XuanQiao is derived from [Hikari](https://github.com/hikari-py/hikari) by Nekokatt and
davfsa, [Hikari Arc](https://github.com/hypergonial/hikari-arc) by hypergonial, and
vendors [Alluka](https://github.com/FasterSpeeding/Alluka) by FasterSpeeding. Original
copyright notices and licence texts are preserved in [`LICENSE`](LICENSE),
[`NOTICE`](NOTICE) and [`licenses/`](licenses/).

XuanQiao itself is Copyright © 2026-present TangSan and distributed under the MIT
licence.
