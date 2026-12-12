# 网关

XuanQiao 使用 Discord Gateway v10。

## 生命周期

1. 通过 `GET /gateway/bot` 获取推荐的 URL 与分片数量。
2. 与 `wss://gateway.discord.gg/?v=10&encoding=json` 建立压缩或普通 WebSocket 连接。
3. 接收 `Hello`（opcode 10）并开始心跳。
4. 发送 `Identify`（opcode 2）或 `Resume`（opcode 6）。
5. 将类型化事件分发到事件管理器。
6. 收到 `Reconnect`（opcode 7）时关闭连接、重连并 resume。
7. 收到 `Invalid Session`（opcode 9）时选择 resume 或重新 identify。

`GatewayBot` 会自动处理这些流程，包括 zlib 压缩、成员分块与分片健康状态。

## 分片

`GatewayBot(shard_count=...)` 会覆盖 Discord 的建议值。每个 `GatewayShard` 都拥有自己的
WebSocket、速率限制器和心跳。`bot.shards` 按 ID 暴露它们。

在会话仍可 resume 期间，`shard_count` 不能减少；Discord 会拒绝 resume 时的分片数量
变更。

## intents（意图）

接收大多数事件都需要 intents。请始终请求最小集合：

```python
intents = xq.Intents.GUILD_MESSAGES | xq.Intents.MESSAGE_CONTENT
bot = xq.GatewayBot(token, intents=intents)
```

特权 intents（`GUILD_MEMBERS`、`GUILD_PRESENCES`、`MESSAGE_CONTENT`）必须在
Developer Portal 中启用。

## 事件

所有事件都是不可变的 `attrs` 类，从 `xuanqiao` 导出。可以使用装饰器或 `bot.listen`
注册处理程序：

```python
@bot.listen()
async def on_member_join(event: xq.MemberCreateEvent) -> None:
    ...
```

已实现以下事件族：

- 应用、自动审核、频道与子区
- 服务器、成员、角色、邀请、集成、Webhook、音效板音效
- 消息、反应、投票
- 交互、Stage 实例、计划事件
- 变现权益与订阅
- 语音状态/服务器更新、语音频道效果
- 生命周期（`StartingEvent`、`StartedEvent`、`StoppingEvent`、`StoppedEvent`）

`GatewayShard.request_soundboard_sounds([guild_id, ...])` 发送 opcode 31；响应会按每个
服务器以一条 `SoundboardSoundsEvent` 到达。

已知缺口见[兼容性](../compatibility/index.md)。
