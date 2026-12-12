# 语音网关

XuanQiao 实现语音网关 **v8**，这是唯一未被弃用的版本。版本 8 增加了带缓冲的 resume，
并要求在心跳和 resume 中携带 `seq_ack`。

## 握手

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

两个主网关事件都是必需的。XuanQiao 从不复用之前的 `VOICE_SERVER_UPDATE`；切换频道会
签发新的 token，即使端点没有变化。

## UDP 与 select protocol

1. 向 `ip:port` 打开 UDP 套接字。
2. 发送 74 字节的 IP 发现请求。
3. 使用发现到的地址/端口和协商好的加密模式发送 opcode 1 `Select Protocol`。这必须在
   **每个会话中只发生一次**；再次发送会以代码 4006 关闭套接字。
4. 接收 opcode 4 `Session Description`，其中包含 `secret_key` 和
   `dave_protocol_version`。

## 心跳

```json
{"op": 3, "d": {"t": 1700000000000, "seq_ack": 42}}
```

`seq_ack` 是最后收到的序列号（如果没有则为 `-1`）。在两次未收到确认后，XuanQiao 会
关闭连接并重新连接。

## DAVE 信令

| Opcode | 方向 | 处理 |
|---|---|---|
| 21 Prepare Transition | 服务器 | 保存过渡；在降级时启用 passthrough；发送 23 |
| 22 Execute Transition | 服务器 | 应用密钥棘轮；升级后禁用 passthrough |
| 23 Transition Ready | 客户端 | 在 commit/welcome 处理完成后发送 |
| 24 Prepare Epoch | 服务器 | `epoch == 1` 时创建新的 MLS 组并发送 key package |
| 25 MLS External Sender | 服务器（binary） | 保存并应用到后端 |
| 26 MLS Key Package | 客户端（binary） | 每次待处理的加入使用一次性 key package |
| 27 MLS Proposals | 服务器（binary） | 追加或撤销提案，并以 28 回复 |
| 28 MLS Commit Welcome | 客户端（binary） | commit 后跟可选的 welcome |
| 29 Announce Commit Transition | 服务器（binary） | 处理 commit、准备过渡、发送 23 |
| 30 MLS Welcome | 服务器（binary） | 加入组、准备过渡、发送 23 |
| 31 Invalid Commit Welcome | 客户端 | 在 commit/welcome 失败后请求重新添加 |

二进制服务器消息的帧格式为 `uint16 sequence | uint8 opcode | payload`；客户端消息为
`uint8 opcode | payload`。

## 重新连接

连接异常关闭时，XuanQiao 会首先尝试 resume：重新打开 WebSocket，并使用原始的
`session_id`、token 和 `seq_ack` 发送 opcode 7。成功的 resume 会保留 SSRC、传输密钥和
DAVE MLS 组，因此播放和解密无需重新握手即可继续。如果语音服务器拒绝 resume，连接会回退
到完整的 identify 并重复整个握手（包括 IP 发现和 select protocol）。新的语音服务器更新
（频道切换或新会话）始终从完整的 identify 开始。显式关闭（`4014`、`4021`、`4022` 等）
不会触发重连。

## 参考

- <https://discord.com/developers/docs/topics/voice-connections>
- <https://discord.com/developers/docs/topics/opcodes-and-status-codes#voice>
- <https://daveprotocol.com/>
