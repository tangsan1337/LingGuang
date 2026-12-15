[English](README.md) | **Русский** | [中文](README.zh.md)

# XuanQiao (玄桥)

**XuanQiao** — современный строго типизированный асинхронный фреймворк Discord для
Python. Он объединяет проверенное ядро Discord из Hikari с системой команд Arc и
добавляет полноценную голосовую подсистему, включая аудио Opus, шифрование транспорта
RTP и сквозное шифрование DAVE.

```python
import xuanqiao as xq

bot = xq.GatewayBot("TOKEN", intents=xq.Intents.ALL_UNPRIVILEGED)


@bot.listen()
async def on_message_create(event: xq.MessageCreateEvent) -> None:
    if event.message.content == "!ping":
        await event.message.respond("pong!")


bot.run()
```

Полная документация, включая сгенерированный справочник API, доступна на
<https://tangsan1337.github.io/XuanQiao/> на
[English](https://tangsan1337.github.io/XuanQiao/),
[Русском](https://tangsan1337.github.io/XuanQiao/ru/) и
[中文](https://tangsan1337.github.io/XuanQiao/zh/).

## Автор и мейнтейнер

**XuanQiao (玄桥)** создан и поддерживается **TangSan**.

- **Автор и мейнтейнер:** TangSan
- **GitHub:** https://github.com/tangsan1337
- **Discord:** tangsan1337
- **Telegram:** [@tangsan1337](https://t.me/tangsan1337)
- **Email:** [danya.fominix@yandex.ru](mailto:danya.fominix@yandex.ru)

## Возможности

- **Полное ядро Discord** — REST, Gateway, шардинг, кэширование, лимиты запросов,
  взаимодействия, компоненты (включая Components V2), AutoMod, запланированные события,
  опросы, монетизация, подписки, звуковая панель, профили идентичности приложений (игровая
  статистика), эмодзи приложений, целевые пользователи приглашений и многое другое. См.
  [Компоненты и модальные окна](docs/components/index.md) и автономный
  [`docs/components/components_builder.html`](docs/components/components_builder.html).
- **Современная система команд** — слэш-команды, команды сообщений и пользователей; группы
  и подкоманды; типизированные опции; автодополнение; хуки; проверки; внедрение
  зависимостей; расширения и плагины. Arc интегрирован как `xuanqiao.arc`.
- **Полный голосовой стек** — Voice Gateway v8, обнаружение UDP/IP, RTP, AEAD-шифрование
  транспорта (`aead_aes256_gcm_rtpsize` и `aead_xchacha20_poly1305_rtpsize`),
  кодирование/декодирование Opus, размеренный плеер, конвейер приёма и обработка
  переподключений.
- **DAVE E2EE** — обязательное сквозное шифрование голоса от Discord. XuanQiao поставляет
  привязки к официальному C API `libdave` и бэкенд `davey` (Rust/OpenMLS) и никогда
  молча не понижает E2EE-звонок до открытого текста.
- **Строгая типизация** — Pyright `strict`, Ruff `ALL`, `py.typed`, никаких лазеек через
  `Any` в новом коде.
- **Честное покрытие** — см. [`API_COVERAGE.md`](API_COVERAGE.md) с матрицей возможностей,
  источниками и статусом тестов, а также
  [`docs/audit/official-api-audit.md`](docs/audit/official-api-audit.md) — воспроизводимое
  сравнение с официальным репозиторием документации.

## Установка

XuanQiao не публикуется на PyPI. Установите его из репозитория:

```bash
git clone https://github.com/tangsan1337/XuanQiao.git
cd XuanQiao
python -m pip install -e ".[voice]"
```

Дополнительные наборы (extras) выбираются в той же команде:

```bash
python -m pip install -e ".[speedups]"   # orjson, ciso8601, zstd, ускорения aiohttp
python -m pip install -e ".[voice]"      # PyNaCl, cryptography, davey, привязки opus
python -m pip install -e ".[server]"     # PyNaCl для сервера взаимодействий
python -m pip install -e ".[cron]"       # croniter для cron-расписаний
python -m pip install -e ".[dev]"        # watchfiles для горячей перезагрузки при разработке
```

Для установки без режима редактирования напрямую из git:

```bash
python -m pip install "xuanqiao[voice] @ git+https://github.com/tangsan1337/XuanQiao.git"
```

libopus — нативная зависимость для воспроизведения и приёма PCM. Установите её через
операционную систему (`libopus0` в Debian/Ubuntu, `opus` через Homebrew) или укажите
`XUANQIAO_OPUS_PATH` на путь к разделяемой библиотеке.

Для DAVE установите `davey` (входит в extra `voice`) или укажите XuanQiao путь к
официальной сборке libdave от Discord:

```bash
export LIBDAVE_PATH=/path/to/libdave.so   # или libdave.dll / libdave.dylib
```

## Команды (Arc)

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

## Примеры

Готовые к запуску боты находятся в [`examples/`](examples/): команды Arc, компоненты и
модальные окна, контекстные меню, хуки, события шлюза, опросы, вебхуки, запланированные
события и воспроизведение/приём голоса. Полный список см. в
[`examples/README.md`](examples/README.md).

## Голос

```python
import xuanqiao as xq
from xuanqiao.voice.audio import FFmpegSource

connection = await bot.voice.connect(guild, channel)

# Play a file (decoded to 48 kHz stereo PCM through ffmpeg).
await connection.play(FFmpegSource("music.ogg"))
await connection.wait_for_audio()
await connection.disconnect()
```

Приём аудио:

```python
def on_audio(user_id: int, pcm: bytes) -> None:
    ...  # 48 kHz, stereo, signed 16-bit little-endian, 20 ms per frame


connection.add_audio_sink(on_audio)
```

Архитектуру, подробности DAVE и коды верификации DAVE см. в [`docs/voice/`](docs/voice/).

## Архитектура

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

Слои взаимодействуют только через небольшие интерфейсы, поэтому шлюз, медиаплоскость и
аудиодвижок можно тестировать и переиспользовать независимо.

## Разработка

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[voice]" pytest pytest-asyncio pyright ruff
.venv/Scripts/python -m pytest tests
.venv/Scripts/ruff check xuanqiao tests examples
.venv/Scripts/pyright
```

Горячая перезагрузка во время разработки:

```bash
xuanqiao dev bot.py --extensions extensions --guild-id 123456789012345678
```

См. [Горячая перезагрузка](docs/development/hot-reload.md) — что перезагружается и какие
есть ограничения. [Справочник CLI](docs/development/cli.md) перечисляет все опции
`xuanqiao dev`.

Руководство по участию и проверки, которые должны пройти перед слиянием pull request,
см. в [CONTRIBUTING.md](CONTRIBUTING.md).

## Атрибуция и лицензия

XuanQiao основан на [Hikari](https://github.com/hikari-py/hikari) от Nekokatt и davfsa,
[Hikari Arc](https://github.com/hypergonial/hikari-arc) от hypergonial и включает
вендоризованную библиотеку [Alluka](https://github.com/FasterSpeeding/Alluka) от
FasterSpeeding. Оригинальные уведомления об авторских правах и тексты лицензий сохранены в
[`LICENSE`](LICENSE), [`NOTICE`](NOTICE) и [`licenses/`](licenses/).

XuanQiao распространяется под лицензией MIT, Copyright © 2026-present TangSan.
