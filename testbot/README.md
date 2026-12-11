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
OWNER_IDs=455794521477873675, # опционально: ID для owner-only команд
```

`GUILD_ID` сильно ускоряет разработку: глобальные команды Discord обновляет до
часа, гильдейские — сразу. Если оставить поле пустым, команды будут глобальными.

`OWNER_IDs` — список ID через запятую, точку с запятой или пробел. Пустые
элементы и висячая запятая игнорируются, поэтому значение вида
`455794521477873675,` корректно. Дополнительно всегда считаются владельцами
владелец приложения и участники его команды (`client.owner_ids`).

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
| `/debug` | версии, шарды, кэш, голосовые подключения и доступность Opus/libdave/davey (только владельцы) |
| `/join [channel]` | подключение к голосовому каналу, согласование транспорта и DAVE |
| `/leave` | отключение и очистка состояния |
| `/vcinfo` | транспорт, DAVE, privacy code, задержки, участники |
| `/tone [seconds]` | генерация синуса 440 Гц и воспроизведение через `WavFileSource` |
| `/listen [seconds]` | приём: RTP- и DAVE-дешифрование, Opus-декодирование, уровень по каждому участнику |

`/join` без аргумента подключается к голосовому каналу, в котором находится
вызывающий. `/tone` не требует ffmpeg: WAV генерируется стандартной библиотекой.
`/listen` нужно запускать, пока говорит второй клиент (или другой экземпляр бота
играет `/tone`).

## Голос и DAVE

- Для реального голоса нужны Opus и backend DAVE. Без них подключение
  завершается fail-closed с кодом `4017`, а не переходит в открытый текст.
- Положите `opus.dll` и `libdave.dll` (или `libopus.so`/`libdave.so`) в
  `testbot/vendor/` — бот сам выставит `XUANQIAO_OPUS_PATH` и `LIBDAVE_PATH`.
  Папка `vendor/` исключена из Git.
- Явные значения `XUANQIAO_OPUS_PATH` и `LIBDAVE_PATH` в `.env` имеют
  приоритет над автопоиском.
- Готовые сборки: [libopus](https://github.com/xiph/opus/releases) и
  [libdave](https://github.com/discord/libdave/releases).
- `/tone` заранее проверяет Opus и подсказывает, куда положить библиотеку.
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
