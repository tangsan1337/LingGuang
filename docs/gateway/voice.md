# Voice Gateway

XuanQiao implements voice gateway **v8**, the only non-deprecated version. Version 8
adds buffered resume and requires `seq_ack` in heartbeats and resumes.

## Handshake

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

Both main-gateway events are required. XuanQiao never reuses a previous
`VOICE_SERVER_UPDATE`; a channel move issues a new token even when the endpoint is
unchanged.

## UDP and select protocol

1. Open a UDP socket to `ip:port`.
2. Send the 74-byte IP discovery request.
3. Send opcode 1 `Select Protocol` with the discovered address/port and the negotiated
   encryption mode. This must happen **once per session**; sending it again closes the
   socket with code 4006.
4. Receive opcode 4 `Session Description` with `secret_key` and
   `dave_protocol_version`.

## Heartbeats

```json
{"op": 3, "d": {"t": 1700000000000, "seq_ack": 42}}
```

`seq_ack` is the last sequence number received (`-1` if none). After two missed
acknowledgements XuanQiao closes the connection and reconnects.

## DAVE signalling

| Opcode | Direction | Handling |
|---|---|---|
| 21 Prepare Transition | server | store transition; enable passthrough on downgrade; send 23 |
| 22 Execute Transition | server | apply key ratchets; disable passthrough after an upgrade |
| 23 Transition Ready | client | sent after commit/welcome processing |
| 24 Prepare Epoch | server | `epoch == 1` creates a new MLS group and sends a key package |
| 25 MLS External Sender | server (binary) | store and apply to the backend |
| 26 MLS Key Package | client (binary) | one-time key package per pending join |
| 27 MLS Proposals | server (binary) | append/revoke proposals, reply with 28 |
| 28 MLS Commit Welcome | client (binary) | commit followed by optional welcome |
| 29 Announce Commit Transition | server (binary) | process commit, prepare transition, send 23 |
| 30 MLS Welcome | server (binary) | join group, prepare transition, send 23 |
| 31 Invalid Commit Welcome | client | request re-add after a failed commit/welcome |

Binary server messages are framed as `uint16 sequence | uint8 opcode | payload`.
Client messages are `uint8 opcode | payload`.

## Reconnect

On an abnormal close XuanQiao first tries a resume: the WebSocket is reopened and
opcode 7 is sent with the original `session_id`, token and `seq_ack`. A successful
resume keeps the SSRC, the transport key and the DAVE MLS group, so playback and
decryption continue without a new handshake. If the voice server rejects the resume,
the connection falls back to a full identify and repeats the whole handshake
(including IP discovery and select protocol). A new voice server update (a channel
move or a new session) always starts from a full identify. Explicit closes (`4014`,
`4021`, `4022`, ...) do not reconnect.

## References

- <https://discord.com/developers/docs/topics/voice-connections>
- <https://discord.com/developers/docs/topics/opcodes-and-status-codes#voice>
- <https://daveprotocol.com/>
