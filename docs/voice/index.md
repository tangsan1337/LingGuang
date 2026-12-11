# Voice

XuanQiao ships a complete voice implementation, not a wrapper around an external
voice server. It supports:

- Voice Gateway v8 with buffered resume
- UDP IP discovery, RTP framing and AEAD transport encryption
- Opus encode/decode at 48 kHz stereo
- paced playback, pause/resume, volume and queueing
- receiving and decoding other participants
- DAVE end-to-end encryption through `libdave` or `davey`
- automatic reconnect with fresh voice server data

## Connecting

```python
connection = await bot.voice.connect(guild, channel)
```

Or through the interface directly:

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

The convenience method is additive; the classic `connect_to` protocol is unchanged for
custom voice implementations.

## Playing audio

```python
from xuanqiao.voice.audio import FFmpegSource, PCMFileSource, WavFileSource

await connection.play(FFmpegSource("track.ogg"))
```

Sources yield 20 ms frames of signed 16-bit little-endian stereo PCM at 48 kHz. Built-in
sources:

| Source | Notes |
|---|---|
| `PCMFileSource` | raw PCM, no header |
| `WavFileSource` | 16-bit WAV at 48 kHz; mono is duplicated to stereo |
| `FFmpegSource` | any format `ffmpeg` can decode |
| `SilenceSource` | fixed duration of silence |

Control playback:

```python
await connection.pause()
await connection.resume()
connection.volume = 0.7
await connection.wait_for_audio()
await connection.stop()
```

The player sends five silence frames after each source to avoid Opus interpolation, as
recommended by Discord.

## Receiving audio

```python
def on_audio(user_id: int, pcm: bytes) -> None:
    ...


connection.add_audio_sink(on_audio)
```

Sinks receive decoded PCM in the same 48 kHz stereo format. Async callbacks are
supported and are tracked so `disconnect()` can wait for them.

## State and events

```python
connection.ssrc
connection.mode                  # negotiated transport encryption mode
connection.dave_protocol_version # 0 for transport-only, 1 for DAVE
connection.privacy_code          # DAVE voice privacy code
connection.latency               # voice WebSocket RTT
connection.udp_latency           # UDP keep-alive RTT
connection.participants          # {user_id: ssrc} observed in the channel
```

Move to another channel (the connection reconnects with fresh voice server data):

```python
await connection.move_to(new_channel)
```

Voice events are dispatched through the normal event manager:

- `VoiceReadyEvent`
- `VoiceSpeakingUpdateEvent`
- `VoiceClientConnectEvent`
- `VoiceClientDisconnectEvent`
- `VoiceDaveStateEvent`
- `VoiceAudioReceiveErrorEvent`

## Disconnecting

```python
await connection.disconnect()
```

This stops playback, closes the receiver, closes UDP, closes the voice WebSocket,
releases DAVE state and asks the owner component to send a voice state update leaving
the channel. `bot.voice.close()` closes every connection.

## Reconnect and channel moves

`VoiceConnectionImpl.notify()` consumes gateway `VOICE_STATE_UPDATE` and
`VOICE_SERVER_UPDATE` events. A move or a new voice server triggers a reconnect using
the new token, endpoint and session ID; stale data is never reused. Explicit close
codes (`4014`, `4021`, `4022`, `4017`, ...) are treated as terminal.

See [DAVE](dave.md), [audio engine](audio.md) and
[troubleshooting](troubleshooting.md).
