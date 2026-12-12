# Голосовой шлюз

XuanQiao реализует голосовой шлюз **v8** — единственную не устаревшую версию. Версия 8
добавляет буферизованный resume и требует `seq_ack` в heartbeat и при resume.

## Рукопожатие

```text
Main gateway ── op 4 Voice State Update ──▶ Discord
               ◀── VOICE_STATE_UPDATE (session_id)
               ◀── VOICE_SERVER_UPDATE (token, endpoint)

Voice WebSocket wss://<endpoint>/?v=8
               ── op 0 Identify {server_id, user_id, session_id, token,
                                  max_dave_protocol_version} ──▶
               ◀── op 8 Hello {heartbeat_interval, v}
               ◀── op 2 Ready {ssrc, ip, port, modes}
```

Оба события основного шлюза обязательны. XuanQiao никогда не переиспользует предыдущий
`VOICE_SERVER_UPDATE`; при переходе в другой канал выдаётся новый токен, даже если
эндпоинт не изменился.

## UDP и select protocol

1. Открытие UDP-сокета к `ip:port`.
2. Отправка 74-байтового запроса IP-обнаружения.
3. Отправка opcode 1 `Select Protocol` с обнаруженным адресом/портом и согласованным
   режимом шифрования. Это должно происходить **один раз за сессию**; повторная отправка
   закрывает сокет с кодом 4006.
4. Получение opcode 4 `Session Description` с `secret_key` и `dave_protocol_version`.

## Heartbeat

```json
{"op": 3, "d": {"t": 1700000000000, "seq_ack": 42}}
```

`seq_ack` — последний полученный порядковый номер (`-1`, если номеров ещё не было). После
двух пропущенных подтверждений XuanQiao закрывает соединение и переподключается.

## Сигнализация DAVE

| Opcode | Направление | Обработка |
|---|---|---|
| 21 Prepare Transition | сервер | сохранить переход; включить passthrough при downgrade; отправить 23 |
| 22 Execute Transition | сервер | применить ротации ключей; отключить passthrough после апгрейда |
| 23 Transition Ready | клиент | отправляется после обработки commit/welcome |
| 24 Prepare Epoch | сервер | `epoch == 1` создаёт новую группу MLS и отправляет key package |
| 25 MLS External Sender | сервер (binary) | сохранить и применить в бэкенде |
| 26 MLS Key Package | клиент (binary) | одноразовый key package для каждого ожидающего join |
| 27 MLS Proposals | сервер (binary) | добавить или отозвать предложения, ответить 28 |
| 28 MLS Commit Welcome | клиент (binary) | commit, за которым следует необязательный welcome |
| 29 Announce Commit Transition | сервер (binary) | обработать commit, подготовить переход, отправить 23 |
| 30 MLS Welcome | сервер (binary) | войти в группу, подготовить переход, отправить 23 |
| 31 Invalid Commit Welcome | клиент | запросить повторное добавление после неудачного commit/welcome |

Бинарные сообщения сервера имеют формат `uint16 sequence | uint8 opcode | payload`.
Сообщения клиента — `uint8 opcode | payload`.

## Переподключение

При аномальном закрытии XuanQiao сначала пытается выполнить resume: WebSocket открывается
заново, а opcode 7 отправляется с исходными `session_id`, токеном и `seq_ack`. Успешный
resume сохраняет SSRC, транспортный ключ и группу DAVE MLS, поэтому воспроизведение и
расшифровка продолжаются без нового рукопожатия. Если голосовой сервер отклоняет resume,
соединение переходит к полному identify и повторяет всё рукопожатие (включая
IP-обнаружение и select protocol). Новое обновление голосового сервера (смена канала или
новая сессия) всегда начинается с полного identify. Явные закрытия (`4014`, `4021`,
`4022`, ...) не приводят к переподключению.

## Ссылки

- <https://discord.com/developers/docs/topics/voice-connections>
- <https://discord.com/developers/docs/topics/opcodes-and-status-codes#voice>
- <https://daveprotocol.com/>
