# 架构概览

XuanQiao (玄桥) 由三个边界明确的层组成。

## 1. Discord 核心（`xuanqiao/`）

核心源自 Hikari，并保留了其经过实践检验的机制：

- `impl/gateway_bot.py`、`impl/shard.py`、`impl/rest.py`、`impl/buckets.py`
  —— 网关生命周期、分片、REST 路由与速率限制。
- `impl/event_manager.py`、`impl/event_factory.py` —— 将原始 dispatch 转换为类型化事件。
- `impl/cache.py`、`impl/entity_factory.py` —— 实体构建与缓存。
- `api/` —— 抽象接口（`RESTClient`、`EventManager`、`Cache` 等）。
- 领域模块（`guilds.py`、`channels.py`、`messages.py`、`interactions/` 等）
  —— 不可变的类型化 Discord 模型。

`GatewayBot` 负责把各个组件连接起来。语音子系统除了小型的 `VoiceComponent` 接口、
事件管理器和分片 API 之外，不会触及核心内部。

## 2. 命令框架（`xuanqiao/arc/`）

Arc 作为一等子包集成，而不是外部依赖：

- `client.py` —— 网关客户端与 REST 客户端。
- `command/` —— 斜杠命令、消息命令与用户命令，以及命令组和子命令。
- `abc/` —— 选项、钩子、检查、限流器与转换器。
- `context.py` —— 交互响应辅助函数与自动补全数据。
- `extension.py`、`plugin.py` —— 扩展加载与插件基类。
- `internal/sync.py` —— 与 Discord 同步命令。

依赖注入位于 `xuanqiao/alluka`（以 vendored 方式引入的 BSD-3-Clause 项目），并以
`arc.Injector`、`arc.inject`、`arc.InjectorOverridingContext` 的形式重新导出。

Arc 过去导入 `hikari`；重命名之后改为导入 `xuanqiao`，因此只有一层模型和一套事件系统。

## 3. 语音子系统（`xuanqiao/voice/`）

语音部分被有意拆分为相互独立的层：

| 层 | 模块 | 职责 |
|---|---|---|
| 控制 | `gateway.py` | WebSocket v8 握手、心跳、select protocol、speaking、DAVE 信令 |
| 媒体 | `media.py` | UDP 套接字、RTP 状态、传输加密、DAVE 帧加解密 |
| 传输 | `udp.py`、`rtp.py`、`encryption.py` | 数据报、IP 发现、RTP 解析、AEAD |
| E2EE | `dave/` | `libdave`（ctypes）与 `davey` 两种后端，统一在同一协议之后 |
| 音频 | `audio/` | Opus 编解码、音源、播放器、接收器 |
| 公共 API | `connection.py` | 实现 `api.voice.VoiceConnection`，组合各层 |

依赖只向下指向：`connection` → `media`/`gateway` → 传输/DAVE。
任何一层都不包含另一层状态机的副本。

### 连接流程

1. `VoiceComponent.connect_to` 发送网关操作码 4（语音状态更新），并等待
   `VOICE_STATE_UPDATE` 与 `VOICE_SERVER_UPDATE` 两者。
2. `VoiceGateway` 打开语音 WebSocket（`?v=8`），等待 `Hello`，发送带有
   `max_dave_protocol_version` 的 `Identify`，等待 `Ready`。
3. `VoiceMedia` 打开 UDP，执行 IP 发现，随后网关只发送一次 `Select Protocol`。
4. Discord 回复 `Session Description`；传输加密随即安装，音频接收循环启动。
5. 如果协商启用 DAVE，网关会初始化后端、发送密钥包，并处理提案、提交、欢迎与状态转换。

语音服务器数据从不在会话之间缓存；每次重连都使用最新的 `VOICE_SERVER_UPDATE`。

## 错误模型

- `xuanqiao.errors` 包含核心错误（`XuanQiaoError`、`HTTPError` 等）。
- `xuanqiao.voice.errors` 包含语音专用错误
  （`VoiceGatewayClosedError`、`EncryptionError`、`DaveUnavailableError` 等）。
- 需要 DAVE 的调用在失败时保持关闭（fail closed）：如果没有任何后端可用，连接会以
  代码 `4017` 关闭，而不是发送明文。
