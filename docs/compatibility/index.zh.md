# 兼容性

XuanQiao (玄桥) 的目标是覆盖 Discord 开发者平台，而不仅仅是 Hikari 已实现的那部分。

权威且持续更新的矩阵是
[`API_COVERAGE.md`](https://github.com/tangsan1337/XuanQiao/blob/master/API_COVERAGE.md)。
它针对每个 REST 资源、网关事件和语音功能记录了：

- Hikari 是否实现，
- XuanQiao 是否实现，
- 审计所依据的官方来源，
- 测试状态。

## 审计基线

| 项目 | 值 |
|---|---|
| 审计日期 | 2026-12-11 |
| Discord REST API | v10 |
| 网关（主 WebSocket） | v10 |
| 语音网关 | v8 |
| DAVE 协议 | v1 |
| 主要来源 | docs.discord.com、discord/discord-api-docs、discord/dave-protocol、discord/libdave |
| 次要来源 | libs.advaith.io 对比表 |

主网关/REST 版本与语音网关版本是两个独立的维度。XuanQiao 以 `?v=10` 连接主网关；
语音 WebSocket 使用 `?v=8`，这是 Discord 文档中记录的最高版本。请求更新的语音版本
并不会升级协议：Discord 会静默使用当前可用的最新版本。

## 状态含义

- **Implemented** —— 端点、事件或功能已被解析，以类型化形式暴露，并且有测试。
- **Partially Implemented** —— 可以使用，但缺少部分 payload 字段、子功能或真实环境验证。
- **Missing** —— 尚未实现。
- **Not Applicable** —— 不属于机器人/应用 API（例如 Social SDK 大厅）。
- **Blocked by Discord** —— 已有文档但对机器人不可用，或在官方文档中仅被提及而无契约。

## 已知缺口（截至审计日期）

- 当前官方 Discord 文档中没有公会级角色连接端点，因此无法依据经过验证的契约实现。
- 目前还没有视频/Go Live 传输管线。DAVE 可以保护视频帧，但媒体平面当前仅承载
  Opus 音频。
- 语音/DAVE 的线上 Discord 集成测试属于发布检查清单项目，不在默认单元测试套件之内。

音效板、订阅、邀请目标用户、应用标识配置（游戏统计）、计算权限端点、公开公会小部件、
`THREAD_MEMBER_UPDATE`、`VOICE_CHANNEL_EFFECT_SEND` 以及网关操作码 31 均已实现，
并配有单元测试。

逐端点的完整审计（包括已废弃与不适用的路由）记录在
[`docs/audit/official-api-audit.md`](../audit/official-api-audit.md) 中。

这些缺口被明确跟踪，以免项目夸大覆盖率。
