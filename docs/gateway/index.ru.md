# Шлюз

XuanQiao использует Discord Gateway v10.

## Жизненный цикл

1. `GET /gateway/bot` для получения рекомендованного URL и количества шардов.
2. Открытие сжатого или обычного WebSocket к `wss://gateway.discord.gg/?v=10&encoding=json`.
3. Получение `Hello` (opcode 10) и запуск heartbeat.
4. Отправка `Identify` (opcode 2) или `Resume` (opcode 6).
5. Диспетчеризация типизированных событий в менеджер событий.
6. При `Reconnect` (opcode 7) — закрытие, переподключение и resume.
7. При `Invalid Session` (opcode 9) — либо resume, либо повторный identify.

`GatewayBot` управляет всем этим автоматически, включая zlib-сжатие, чанкинг участников и
работоспособность шардов.

## Шардинг

`GatewayBot(shard_count=...)` переопределяет рекомендацию Discord. У каждого
`GatewayShard` собственный WebSocket, рейт-лимитер и heartbeat. `bot.shards` предоставляет
к ним доступ по ID.

`shard_count` не должен уменьшаться, пока сессия допускает resume; Discord отклоняет
изменения количества шардов при resume.

## Интенты

Интенты необходимы для получения большинства событий. Всегда запрашивайте минимальный
набор:

```python
intents = xq.Intents.GUILD_MESSAGES | xq.Intents.MESSAGE_CONTENT
bot = xq.GatewayBot(token, intents=intents)
```

Привилегированные интенты (`GUILD_MEMBERS`, `GUILD_PRESENCES`, `MESSAGE_CONTENT`) должны
быть включены в Developer Portal.

## События

Все события — неизменяемые классы `attrs`, экспортируемые из `xuanqiao`. Регистрируйте
обработчики с помощью декораторов или `bot.listen`:

```python
@bot.listen()
async def on_member_join(event: xq.MemberCreateEvent) -> None:
    ...
```

Реализованы следующие семейства событий:

- приложения, авто-модерация, каналы и ветки
- гильдии, участники, роли, приглашения, интеграции, вебхуки, звуки саундборда
- сообщения, реакции, опросы
- взаимодействия, stage-инстансы, запланированные события
- монетизация: entitlements и подписки
- обновления голосового состояния и голосового сервера, эффекты голосовых каналов
- жизненный цикл (`StartingEvent`, `StartedEvent`, `StoppingEvent`, `StoppedEvent`)

`GatewayShard.request_soundboard_sounds([guild_id, ...])` отправляет opcode 31; ответ
приходит в виде одного `SoundboardSoundsEvent` на каждую гильдию.

Известные пробелы описаны в разделе [совместимость](../compatibility/index.md).
