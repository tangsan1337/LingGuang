[English](README.md) | [Русский](README.ru.md) | **中文**

# XuanQiao（玄桥）

**XuanQiao** 是一个现代、严格类型化、异步优先的 Python Discord 框架。
它融合了 Hikari 久经考验的 Discord 核心与 Arc 的命令框架，并新增了完整的语音子系统，
包括 Opus 音频、RTP 传输加密与 DAVE 端到端加密。

```python
import xuanqiao as xq

bot = xq.GatewayBot("TOKEN", intents=xq.Intents.ALL_UNPRIVILEGED)


@bot.listen()
async def on_message_create(event: xq.MessageCreateEvent) -> None:
    if event.message.content == "!ping":
        await event.message.respond("pong!")


bot.run()
```

完整文档（包括自动生成的 API 参考）位于
<https://tangsan1337.github.io/XuanQiao/>，提供
[English](https://tangsan1337.github.io/XuanQiao/)、
[Русский](https://tangsan1337.github.io/XuanQiao/ru/) 和
[中文](https://tangsan1337.github.io/XuanQiao/zh/) 版本。

## 作者与维护者

**XuanQiao（玄桥）** 由 **TangSan** 创建并维护。

- **作者与维护者：** TangSan
- **GitHub：** https://github.com/tangsan1337
- **Discord：** tangsan1337
- **Telegram：** [@tangsan1337](https://t.me/tangsan1337)
- **邮箱：** [danya.fominix@yandex.ru](mailto:danya.fominix@yandex.ru)

## 特性亮点

- **完整的 Discord 核心** — REST、Gateway、分片、缓存、速率限制、交互、组件（包括
  Components V2）、AutoMod、计划事件、投票、变现、订阅、音板、应用身份档案（游戏统计）、
  应用表情、邀请目标用户等。参见[组件与模态框](docs/components/index.md)以及独立的
  [`docs/components/components_builder.html`](docs/components/components_builder.html)。
- **现代命令框架** — 斜杠命令、消息命令和用户命令；命令组与子命令；带类型的选项；
  自动补全；钩子；检查；依赖注入；扩展与插件。Arc 已集成在 `xuanqiao.arc` 中。
- **完整的语音栈** — Voice Gateway v8、UDP/IP 发现、RTP、AEAD 传输加密
  （`aead_aes256_gcm_rtpsize` 与 `aead_xchacha20_poly1305_rtpsize`）、Opus 编解码、
  节拍播放器、接收管线与重连处理。
- **DAVE 端到端加密** — Discord 强制要求的语音端到端加密。XuanQiao 提供官方 `libdave`
  C API 的绑定以及 `davey`（Rust/OpenMLS）后端，并且绝不会静默地将端到端加密通话降级为
  明文。
- **严格类型化** — Pyright `strict`、Ruff `ALL`、`py.typed`，新代码中不使用 `Any`
  逃避类型检查。
- **透明的覆盖率** — 参见 [`API_COVERAGE.md`](API_COVERAGE.md) 中逐项列出的功能矩阵、
  来源与测试状态，以及 [`docs/audit/official-api-audit.md`](docs/audit/official-api-audit.md)
  中与官方文档仓库的可复现对比。

## 安装

XuanQiao 未发布到 PyPI。请从仓库安装：

```bash
git clone https://github.com/tangsan1337/XuanQiao.git
cd XuanQiao
python -m pip install -e ".[voice]"
```

额外的 extra 在同一命令中选择：

```bash
python -m pip install -e ".[speedups]"   # orjson、ciso8601、zstd、aiohttp 加速
python -m pip install -e ".[voice]"      # PyNaCl、cryptography、davey、opus 绑定
python -m pip install -e ".[server]"     # 交互服务器所需的 PyNaCl
python -m pip install -e ".[cron]"       # 用于 cron 调度的 croniter
python -m pip install -e ".[dev]"        # 开发时热重载所需的 watchfiles
```

直接从 git 进行非可编辑安装：

```bash
python -m pip install "xuanqiao[voice] @ git+https://github.com/tangsan1337/XuanQiao.git"
```

libopus 是 PCM 播放与接收所需的原生依赖。请通过操作系统安装（Debian/Ubuntu 上的
`libopus0`，通过 Homebrew 安装 `opus`），或将 `XUANQIAO_OPUS_PATH` 设置为该共享库的路径。

对于 DAVE，可以安装 `davey`（包含在 `voice` extra 中），或让 XuanQiao 使用 Discord
官方构建的 libdave：

```bash
export LIBDAVE_PATH=/path/to/libdave.so   # 或 libdave.dll / libdave.dylib
```

## 命令（Arc）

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

## 示例

可运行的机器人在 [`examples/`](examples/) 中：Arc 命令、组件与模态框、上下文菜单、钩子、
网关事件、投票、Webhook、计划事件以及语音播放/接收。完整列表见
[`examples/README.md`](examples/README.md)。

## 语音

```python
import xuanqiao as xq
from xuanqiao.voice.audio import FFmpegSource

connection = await bot.voice.connect(guild, channel)

# Play a file (decoded to 48 kHz stereo PCM through ffmpeg).
await connection.play(FFmpegSource("music.ogg"))
await connection.wait_for_audio()
await connection.disconnect()
```

接收音频：

```python
def on_audio(user_id: int, pcm: bytes) -> None:
    ...  # 48 kHz, stereo, signed 16-bit little-endian, 20 ms per frame


connection.add_audio_sink(on_audio)
```

关于架构、DAVE 细节和 DAVE 验证码，参见 [`docs/voice/`](docs/voice/)。

## 架构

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

各层仅通过精简的接口通信，因此网关、媒体平面和音频引擎可以独立测试和复用。

## 开发

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[voice]" pytest pytest-asyncio pyright ruff
.venv/Scripts/python -m pytest tests
.venv/Scripts/ruff check xuanqiao tests examples
.venv/Scripts/pyright
```

开发时的热重载：

```bash
xuanqiao dev bot.py --extensions extensions --guild-id 123456789012345678
```

关于哪些内容会被重载及其限制，参见[热重载](docs/development/hot-reload.md)。
[CLI 参考](docs/development/cli.md)列出了所有 `xuanqiao dev` 选项。

贡献指南以及合并 pull request 前必须通过的检查，参见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 署名与许可

XuanQiao 源自 Nekokatt 和 davfsa 的 [Hikari](https://github.com/hikari-py/hikari)、
hypergonial 的 [Hikari Arc](https://github.com/hypergonial/hikari-arc)，并内置了
FasterSpeeding 的 [Alluka](https://github.com/FasterSpeeding/Alluka)。原始版权声明与许可证
文本保留在 [`LICENSE`](LICENSE)、[`NOTICE`](NOTICE) 和 [`licenses/`](licenses/) 中。

XuanQiao 本身版权归 TangSan 所有（Copyright © 2026-present TangSan），以 MIT 许可证分发。
