# 音频引擎

音频引擎独立于传输层。它负责 PCM 与 Opus 的双向转换；DAVE 与 RTP 由媒体平面负责。

## 格式

- 48 000 Hz
- 2 声道
- 有符号 16 位小端
- 20 ms 帧（每声道 960 个采样，3840 字节）

## Opus

`xuanqiao.voice.audio.OpusEncoder` 和 `OpusDecoder` 通过 `ctypes` 加载 libopus。不需要任何
Python 音频依赖。如果库不在系统搜索路径中，请设置 `XUANQIAO_OPUS_PATH`。

编码器默认值：64 kbit/s、复杂度 10、带内 FEC、预期丢包率 10%。这些与 Discord 推荐的
语音配置一致；如有需要，可通过构造参数调整。

解码器提供 `decode_loss()` 用于丢包隐藏。

## 播放器

`AudioPlayer` 由 `asyncio` 的截止时间驱动，而不是在每次发送后固定休眠一段时间，因此
调度抖动不会累积。如果事件循环落后，它会重新同步，而不是堆积延迟。

功能：

- 将多个音频源排队
- 暂停/继续
- 音量 0.0–2.0
- 循环可重复的音频源
- 说话状态回调（去重）
- 每个音频源之后五个静音帧
- 干净的取消与资源释放

## 音频源

音频源是任何实现了 `__aiter__` 并产出 3840 字节 PCM 帧的对象。`AudioSource` 是可选的
基类。可以在不修改播放器的情况下接入自定义解码器。

## 接收器

`AudioReceiver` 为每个用户保留一个 Opus 解码器，解码帧并将其分发给各个接收器。无效帧
会被丢弃并报告，而不会被当作垃圾数据解码。接收器可以是同步或异步的；异步接收任务会被
追踪，并在关闭时等待完成。

```python
receiver = AudioReceiver()
receiver.add_sink(lambda user_id, pcm: ...)
receiver.push(user_id, opus_frame)
```

连接拥有一个接收器，并暴露 `add_audio_sink` / `remove_audio_sink`。

## 扩展

要添加音频源（例如 Lavalink/FFmpeg 桥接），请实现：

```python
class MySource:
    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        while ...:
            yield pcm_frame  # exactly 3840 bytes
```

要添加音频处理器，请包装一个音频源，并在产出帧之前对其进行转换。
