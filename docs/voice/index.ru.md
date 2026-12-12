# Голос

XuanQiao включает полноценную реализацию голоса, а не обёртку вокруг внешнего
голосового сервера. Поддерживается:

- голосовой шлюз v8 с буферизованным resume
- UDP IP-обнаружение, RTP-фрейминг и AEAD-шифрование транспорта
- кодирование и декодирование Opus в 48 кГц, стерео
- воспроизведение с пейсингом, пауза и продолжение, громкость и очередь
- приём и декодирование других участников
- сквозное шифрование DAVE через `libdave` или `davey`
- автоматическое переподключение со свежими данными голосового сервера

## Подключение

```python
connection = await bot.voice.connect(guild, channel)
```

Либо напрямую через интерфейс:

```python
from xuanqiao.voice import VoiceConnectionImpl

connection = await bot.voice.connect_to(
    guild,
    channel,
    VoiceConnectionImpl,
    deaf=False,
    mute=False,
)
```

Удобный метод лишь дополняет API; классический протокол `connect_to` не изменился для
пользовательских голосовых реализаций.

## Воспроизведение аудио

```python
from xuanqiao.voice.audio import FFmpegSource, PCMFileSource, WavFileSource

await connection.play(FFmpegSource("track.ogg"))
```

Источники выдают 20-мс кадры знакового 16-битного little-endian стерео PCM с частотой
48 кГц. Встроенные источники:

| Источник | Примечания |
|---|---|
| `PCMFileSource` | сырой PCM без заголовка |
| `WavFileSource` | 16-битный WAV с частотой 48 кГц; моно дублируется в стерео |
| `FFmpegSource` | любой формат, который может декодировать `ffmpeg` |
| `SilenceSource` | тишина фиксированной длительности |

Управление воспроизведением:

```python
await connection.pause()
await connection.resume()
connection.volume = 0.7
await connection.wait_for_audio()
await connection.stop()
```

Плеер отправляет пять кадров тишины после каждого источника, чтобы избежать интерполяции
Opus, как рекомендует Discord.

## Приём аудио

```python
def on_audio(user_id: int, pcm: bytes) -> None:
    ...


connection.add_audio_sink(on_audio)
```

Приёмники получают декодированный PCM в том же формате 48 кГц, стерео. Асинхронные
колбэки поддерживаются и отслеживаются, чтобы `disconnect()` мог дождаться их завершения.

## Состояние и события

```python
connection.ssrc
connection.mode                  # negotiated transport encryption mode
connection.dave_protocol_version # 0 for transport-only, 1 for DAVE
connection.privacy_code          # DAVE voice privacy code
connection.latency               # voice WebSocket RTT
connection.udp_latency           # UDP keep-alive RTT
connection.participants          # {user_id: ssrc} observed in the channel
```

Переход в другой канал (соединение переподключается со свежими данными голосового сервера):

```python
await connection.move_to(new_channel)
```

Голосовые события диспатчатся через обычный менеджер событий:

- `VoiceReadyEvent`
- `VoiceSpeakingUpdateEvent`
- `VoiceClientConnectEvent`
- `VoiceClientDisconnectEvent`
- `VoiceDaveStateEvent`
- `VoiceAudioReceiveErrorEvent`

## Отключение

```python
await connection.disconnect()
```

Метод останавливает воспроизведение, закрывает приёмник, закрывает UDP, закрывает
голосовой WebSocket, освобождает состояние DAVE и просит владеющий компонент отправить
обновление голосового состояния с выходом из канала. `bot.voice.close()` закрывает все
соединения.

## Переподключение и смена каналов

`VoiceConnectionImpl.notify()` обрабатывает события шлюза `VOICE_STATE_UPDATE` и
`VOICE_SERVER_UPDATE`. Смена канала или новый голосовой сервер запускает переподключение с
новым токеном, эндпоинтом и ID сессии; устаревшие данные никогда не переиспользуются.
Явные коды закрытия (`4014`, `4021`, `4022`, `4017`, ...) считаются терминальными.

См. [DAVE](dave.md), [аудиодвижок](audio.md) и
[устранение неполадок](troubleshooting.md).
