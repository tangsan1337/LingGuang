# Audio engine

The audio engine is transport-independent. It converts PCM to Opus and back; the media
plane is responsible for DAVE and RTP.

## Format

- 48 000 Hz
- 2 channels
- signed 16-bit little-endian
- 20 ms frames (960 samples per channel, 3840 bytes)

## Opus

`xuanqiao.voice.audio.OpusEncoder` and `OpusDecoder` load libopus through `ctypes`.
No Python audio dependency is required. Set `XUANQIAO_OPUS_PATH` if the library is not
on the system search path.

Encoder defaults: 64 kbit/s, complexity 10, in-band FEC, 10% expected packet loss. These
match Discord's recommended voice profile; tune them through constructor arguments if
needed.

The decoder exposes `decode_loss()` for packet loss concealment.

## Player

`AudioPlayer` is paced by `asyncio` deadlines, not by sleeping a fixed interval after
each send, so scheduling jitter does not accumulate. If the loop falls behind it
resynchronises instead of building a delay.

Features:

- queue multiple sources
- pause/resume
- volume 0.0–2.0
- loop repeatable sources
- speaking state callbacks (deduplicated)
- five silence frames after each source
- clean cancellation and resource closure

## Sources

A source is any object implementing `__aiter__` that yields 3840-byte PCM frames.
`AudioSource` is the optional base class. Custom decoders can be plugged in without
touching the player.

## Receiver

`AudioReceiver` keeps one Opus decoder per user, decodes frames and fans them out to
sinks. Invalid frames are dropped and reported, not decoded as garbage. Sinks can be
synchronous or asynchronous; async sink tasks are tracked and awaited on close.

```python
receiver = AudioReceiver()
receiver.add_sink(lambda user_id, pcm: ...)
receiver.push(user_id, opus_frame)
```

The connection owns a receiver and exposes `add_audio_sink` / `remove_audio_sink`.

## Extending

To add a source (for example a Lavalink/FFmpeg bridge), implement:

```python
class MySource:
    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        while ...:
            yield pcm_frame  # exactly 3840 bytes
```

To add an audio processor, wrap a source and transform frames before yielding them.
