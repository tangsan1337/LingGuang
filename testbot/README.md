# XuanQiao test bot

Небольшой бот для сквозной проверки XuanQiao: слэш-команды Arc, события
Gateway, кэш и голосовая подсистема (транспорт, DAVE, воспроизведение звука).

## Установка

Из корня репозитория:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[voice]"
.\.venv\Scripts\python.exe -m pip install -r .\testbot\requirements.txt
```

Скопируйте `.env.example` в `.env` и укажите токен:

```powershell
Copy-Item .\testbot\.env.example .\testbot\.env
```

```dotenv
DISCORD_TOKEN=ваш-токен
GUILD_ID=123456789012345678   # опционально: мгновенная синхронизация команд
```

`GUILD_ID` сильно ускоряет разработку: глобальные команды Discord обновляет до
часа, гильдейские — сразу. Если оставить поле пустым, команды будут глобальными.

## Запуск

```powershell
.\.venv\Scripts\python.exe .\testbot\bot.py
```

Токен читается только из `.env` рядом с `bot.py`; переменные окружения имеют
приоритет над файлом.

## Команды

| Команда | Что проверяет |
|---|---|
| `/ping` | heartbeat и базовый ответ на взаимодействие |
| `/echo text [times]` | строковые и целочисленные опции, ограничения `min`/`max` |
| `/whoami` | данные пользователя и участника, ephemeral-ответ |
| `/serverinfo` | кэш гильдии и fallback на REST |
| `/join [channel]` | подключение к голосовому каналу, согласование транспорта и DAVE |
| `/leave` | отключение и очистка состояния |
| `/vcinfo` | транспорт, DAVE, privacy code, задержки, участники |
| `/tone [seconds]` | генерация синуса 440 Гц и воспроизведение через `WavFileSource` |

`/join` без аргумента подключается к голосовому каналу, в котором находится
вызывающий. `/tone` не требует ffmpeg: WAV генерируется стандартной библиотекой.

## Голос и DAVE

- Для реального голоса нужны Opus и backend DAVE. Без них подключение
  завершается fail-closed с кодом `4017`, а не переходит в открытый текст.
- `LIBDAVE_PATH` указывает на `libdave.dll`/`libdave.so`, если библиотека не
  лежит рядом с интерпретатором.
- `XUANQIAO_OPUS_PATH` указывает на `opus.dll`/`libopus.so`.
- `vcinfo` показывает negotiated transport mode и версию DAVE. Privacy code
  может быть `unavailable`, если backend его не предоставляет.

## Привилегированные интенты

`ENABLE_MESSAGE_CONTENT=true` включает префиксную команду `!ping`, но требует
включить **Message Content Intent** в Discord Developer Portal. По умолчанию
интент выключен, и бот использует только `GUILDS | GUILD_VOICE_STATES`.

## Права бота

Минимально достаточно `bot` + `applications.commands` для слэш-команд. Для
голоса нужны `Connect` и `Speak` в целевом канале.

## Безопасность

`.env` исключён из Git (`.gitignore` в этой папке и в корне). Не коммитьте
токен и не публикуйте его в логах.
