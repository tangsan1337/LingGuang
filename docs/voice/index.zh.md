# 语音

XuanQiao 提供完整的语音实现，而不是对外部语音服务器的封装。它支持：

- 带缓冲 resume 的语音网关 v8
- UDP IP 发现、RTP 帧封装与 AEAD 传输加密
- 48 kHz 立体声的 Opus 编解码
- 按节奏播放、暂停/继续、音量与队列
- 接收并解码其他参与者
- 通过 `libdave` 或 `davey` 实现的 DAVE 端到端加密
- 使用新的语音服务器数据自动重连

## 连接

```python
connection = await bot.voice.connect(guild, channel)
```

或直接通过接口：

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

便捷方法是对现有 API 的补充；对于自定义语音实现，经典的 `connect_to` 协议保持不变。

## 播放音频

```python
from xuanqiao.voice.audio import FFmpegSource, PCMFileSource, WavFileSource

await connection.play(FFmpegSource("track.ogg"))
```

音频源以 48 kHz 输出 20 ms 的有符号 16 位小端立体声 PCM 帧。内置音频源：

| 音频源 | 说明 |
|---|---|
| `PCMFileSource` | 原始 PCM，无文件头 |
| `WavFileSource` | 48 kHz 的 16 位 WAV；单声道会复制为立体声 |
| `FFmpegSource` | `ffmpeg` 能解码的任意格式 |
| `SilenceSource` | 固定时长的静音 |

控制播放：

```python
await connection.pause()
await connection.resume()
connection.volume = 0.7
await connection.wait_for_audio()
await connection.stop()
```

播放器会在每个音频源之后发送五个静音帧，以避免 Opus 插值，这是 Discord 的建议。

## 接收音频

```python
def on_audio(user_id: int, pcm: bytes) -> None:
    ...


connection.add_audio_sink(on_audio)
```

接收器以相同的 48 kHz 立体声格式接收解码后的 PCM。支持异步回调，并会追踪它们，以便
`disconnect()` 可以等待其完成。

## 状态与事件

```python
connection.ssrc
connection.mode                  # negotiated transport encryption mode
connection.dave_protocol_version # 0 for transport-only, 1 for DAVE
connection.privacy_code          # DAVE voice privacy code
connection.latency               # voice WebSocket RTT
connection.udp_latency           # UDP keep-alive RTT
connection.participants          # {user_id: ssrc} observed in the channel
```

切换到其他频道（连接会使用新的语音服务器数据重新连接）：

```python
await connection.move_to(new_channel)
```

语音事件通过常规事件管理器分发：

- `VoiceReadyEvent`
- `VoiceSpeakingUpdateEvent`
- `VoiceClientConnectEvent`
- `VoiceClientDisconnectEvent`
- `VoiceDaveStateEvent`
- `VoiceAudioReceiveErrorEvent`

## 断开连接

```python
await connection.disconnect()
```

这会停止播放、关闭接收器、关闭 UDP、关闭语音 WebSocket、释放 DAVE 状态，并请求所属
组件发送离开频道的语音状态更新。`bot.voice.close()` 会关闭所有连接。

## 重连与频道切换

`VoiceConnectionImpl.notify()` 消费网关的 `VOICE_STATE_UPDATE` 和
`VOICE_SERVER_UPDATE` 事件。频道切换或新的语音服务器会使用新的 token、端点和会话 ID
触发重连；过期数据绝不会被复用。显式关闭代码（`4014`、`4021`、`4022`、`4017` 等）
被视为终止状态。

见 [DAVE](dave.md)、[音频引擎](audio.md) 和
[故障排查](troubleshooting.md)。
