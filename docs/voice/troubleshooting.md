# Voice troubleshooting

## `DaveUnavailableError` or close code 4017

Discord requires DAVE. Install a backend:

```bash
pip install "xuanqiao[voice]"          # installs davey
# or
export LIBDAVE_PATH=/path/to/libdave.so
```

XuanQiao deliberately does not fall back to plaintext. Do not disable DAVE for normal
voice channels.

## `AudioCodecError: libopus could not be loaded`

Install libopus:

- Debian/Ubuntu: `apt install libopus0`
- Fedora: `dnf install opus`
- macOS: `brew install opus`
- Windows: place `opus.dll` next to your program or set
  `XUANQIAO_OPUS_PATH=C:\path\to\opus.dll`

## No audio is sent

Check, in order:

1. `connection.is_alive`
2. `connection.mode` is not `None`
3. `connection.dave_protocol_version` and `connection.privacy_code`
4. `connection.latency` / `connection.udp_latency`
5. the bot has `SPEAK` and `CONNECT` in the channel
6. the source yields exactly 3840 bytes per frame

Frames are dropped (not sent unencrypted) while DAVE is transitioning. This is expected
for a few hundred milliseconds after joins/leaves.

## No audio is received

- The bot must not be deafened (`deaf=False`, `self_deaf=False`).
- `add_audio_sink` must be called before audio arrives.
- Discord only sends audio for users whose speaking state is known; speaking events map
  SSRC to user IDs.
- libopus is required to decode.

## Voice gateway closes with 4006

`Select Protocol` was sent more than once for the session. XuanQiao sends it exactly
once; if you wrote a custom connection, ensure resumes do not resend it.

## Voice gateway closes with 4014 / 4022

The bot was disconnected or the call was terminated. Do not reconnect for these codes;
XuanQiao treats them as terminal.

## Heartbeat timeouts

The voice gateway expects a heartbeat every `heartbeat_interval` ms with `seq_ack`.
XuanQiao closes and reconnects after two missed acknowledgements. Check for event-loop
blocking work; run CPU-heavy tasks in an executor.

## UDP discovery timeouts

A firewall or NAT may block outbound UDP. IP discovery requires a bidirectional UDP
path to Discord's voice server. Configure the firewall to allow the ephemeral UDP port.
