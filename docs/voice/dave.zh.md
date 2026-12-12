# DAVE 端到端加密

自 **2026 年 3 月 1 日** 起，Discord 仅对非 Stage 的语音和视频通话支持 E2EE。未启用
DAVE 的客户端与机器人会被以关闭代码 `4017` 拒绝。因此 XuanQiao 将 DAVE 作为语音的
必需部分实现，而不是可选附加项。

## 范围

DAVE 对 **Opus 帧** 进行端到端加密。传输加密（AEAD AES-256-GCM 或
XChaCha20-Poly1305）仍然应用于每个 RTP 包。这两层相互独立，且都已实现：

1. DAVE 为组成员加密 Opus payload。
2. 传输加密保护客户端与 Discord SFU 之间的完整 RTP 包。

## 协议版本

XuanQiao 在 `Identify` 中提供 `max_dave_protocol_version = 1`。Discord 可能选择更低的
版本；版本 0 表示仅使用传输加密。XuanQiao 保留对版本 0 的兼容，用于 Stage 频道和降级
过渡，但绝不会对 Discord 要求 E2EE 的通话静默降级：在启用了 DAVE 的连接上由服务器协商
出的版本 0 会以警告形式记录。语音网关版本（`v=8`）与 DAVE 协议版本（`1`）是相互独立的
数字；E2EE 支持通过 `max_dave_protocol_version` 声明，而不是通过 `v`。

## 后端

两个可互换的后端实现了 `xuanqiao.voice.dave.DaveBackend`：

### libdave（官方）

Discord 的 C++ 实现，通过 `ctypes` 从 `dave.h` 加载。设置 `LIBDAVE_PATH` 或传入
`DaveConfig(library_path=...)`。预构建的发行产物见
<https://github.com/discord/libdave/releases>。

该绑定管理：

- `daveSessionCreate/Init/Reset/SetProtocolVersion`
- 外部发送者与已识别用户
- key package、提案、commit 与 welcome
- 每个用户的密钥棘轮
- 加密器与解密器创建、passthrough 与媒体加密
- roster ID 与 MLS 失败回调

XuanQiao 不实现任何密码学原语；所有操作都委托给 libdave。

### davey

基于 OpenMLS 的持续维护的 Rust 实现，以 wheel 形式分发，支持 Windows、macOS 和 Linux
上的 CPython 3.8–3.15。它包含在 XuanQiao 的 `voice` extra 中
（在仓库中执行 `pip install -e ".[voice]"`）。

选择：

```python
from xuanqiao.voice import DaveConfig

config = DaveConfig(backend="auto")           # libdave if configured, else davey
config = DaveConfig(backend="libdave", library_path="/opt/libdave/libdave.so")
config = DaveConfig(backend="davey")
```

如果没有任何可用后端，`create_backend` 会抛出 `DaveUnavailableError`。随后语音网关会以
`4017` 关闭；音频帧绝不会以明文发送。

## 会话流程

1. `Session Description` 提供 `dave_protocol_version`。
2. 当版本 > 0 时，XuanQiao 创建后端并发送 MLS key package（opcode 26）。
3. 网关提供外部发送者（opcode 25，binary）。
4. 提案（opcode 27）被追加或撤销；结果以 opcode 28（`commit || welcome`）发送。
5. 处理 commit（opcode 29）和 welcome（opcode 30），然后准备过渡并发送
   `Transition Ready`（opcode 23）。
6. `Execute Transition`（opcode 22）应用新的密钥棘轮。
7. 降级时（`Prepare Transition`，版本 0）启用 passthrough 模式；再次升级时在 10 秒
   宽限期后禁用。

已识别用户通过 `Clients Connect`（opcode 11）、`Client Disconnect`（opcode 13）和本地
用户 ID 追踪，并传给后端用于提案校验。

## 帧格式

DAVE v1 的 Opus 帧使用：

- AES-128-GCM 密文
- 8 字节截断认证标签
- ULEB128 nonce
- 音频使用空的未加密区间
- 1 字节补充数据大小
- `0xFAFA` 魔术标记

XuanQiao 从不解析或重新实现此格式；由后端处理。这对与未来协议版本的兼容性很重要。

## 隐私代码

`DaveBackend.voice_privacy_code`（以及 `connection.privacy_code`）在后端支持时暴露该组
的可展示隐私代码。`davey` 会暴露它；libdave 的 C API 目前不提供。

## Stage 频道

Discord 文档说明 Stage 频道不强制执行 E2EE。仅在连接到 Stage 频道时传入
`enable_dave=False`。对于其他所有频道，默认值为 `True`，必须保持启用。

## 测试

- 单元测试覆盖后端选择、失败关闭行为、key package 创建和 passthrough 规则。
- 当 `LIBDAVE_PATH` 指向真实的 libdave 构建时，集成测试会加载该库、创建会话、生成
  key package 并验证 passthrough 加密。
- 完整的 MLS 组交换需要两个或更多在线客户端，并在 Discord 测试服务器上执行；见
  [`docs/development/testing.md`](../development/testing.md)。

## 参考

- <https://daveprotocol.com/>
- <https://github.com/discord/dave-protocol>
- <https://github.com/discord/libdave>
