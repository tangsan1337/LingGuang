# 官方 Discord API 审计

本审计对照官方 Discord 文档验证 XuanQiao (玄桥)，并记录哪些内容已实现、哪些内容
有意不实现，以及平台的哪些部分受 Discord 政策限制。

## 审计基线

| 项目 | 值 |
|---|---|
| 审计日期 | 2026-12-11 |
| 来源仓库 | [`discord/discord-api-docs`](https://github.com/discord/discord-api-docs) |
| 来源提交 | `b7cd95f`（2026-12-10，"Age Restricted Labels for Apps"） |
| REST API | v10 |
| 网关 | v10 |
| 语音网关 | v8 |
| DAVE | v1 |
| 复现方式 | 将 `xuanqiao/internal/routes.py` 中的路由和`impl/event_manager.py` 中的 `on_*` 处理器与上述来源进行对照 |

事实来源是官方文档仓库。第三方对比表不用于判定状态。

## 方法

1. 从 `developers/resources/*.mdx`（共 23 个资源文件）中提取所有
   `<Route method="...">...</Route>` 条目。以 Markdown 链接形式书写的路径参数会
   规范化为 `{}`，以便与 `xuanqiao/internal/routes.py` 中 XuanQiao 的路由模板
   进行比较。
2. 提取 `developers/events/gateway-events.mdx` 中所有 `####` 级事件标题，并与
   `EventManagerImpl` 注册的 `on_*` 处理器进行比较。
3. 将 `developers/topics/opcodes-and-status-codes.mdx` 中的网关与语音操作码表分别与
   `xuanqiao/impl/shard.py` 和 `xuanqiao/voice/gateway.py` 进行比较。
4. 逐个检查文档中的端点是否存在于 `xuanqiao/api/rest.py` 的公共 REST 接口中，
   并核对 `xuanqiao/impl/rest.py` 中的实现。

## REST 覆盖率

资源文档包含 **214 个唯一的“方法 + 路径”组合**。XuanQiao 定义了 **223 条路由**：
即文档中的资源，加上记录在 `developers/topics/` 和 `developers/interactions/`
而非 `developers/resources/` 中的 OAuth2、交互和网关端点。

除以下各组之外，所有已文档化的资源路由均已实现。

| 缺失路由 | 原因 | 状态 |
|---|---|---|
| `GET/PATCH/DELETE /lobbies...`（15 条路由） | Lobby API 属于 Social SDK，机器人无法使用。 | **Not Applicable** |
| `GET/PUT/DELETE /channels/{channel}/pins...`（3 条路由） | 这些路由在 `message.mdx` 中被明确标记为 **deprecated**；当前的 `/channels/{channel}/messages/pins` 路由已实现。 | Deprecated |
| `PATCH /guilds/{guild}/members/@me/nick` | 已被明确标记为 **deprecated**，并推荐使用已实现的 `PATCH /guilds/{guild}/members/@me`。 | Deprecated |
| `GET /applications/@me` | 等价的已文档化 OAuth2 端点 `GET /oauth2/applications/@me` 已实现，并由 `fetch_application` 使用。 | Equivalent |

资源文档中的其他所有内容均已实现并配有单元测试，包括近期新增的应用标识配置
（游戏统计）、音效板、订阅、邀请目标用户、计算权限和公开小部件端点。

审计还发现了一些**不在**当前资源文档中的 XuanQiao 路由。它们为兼容性而保留，
不计入覆盖率：

- `DELETE /guilds/{guild}` 与 `GET/PATCH /guilds/{guild}/member-verification` ——
  Discord 已不再文档化的 Hikari 遗留端点。
- `POST /guilds/templates/{template}` —— 未使用的遗留路由；创建模板使用已文档化的
  `POST /guilds/{guild}/templates`。
- OAuth2、交互回调以及 `/gateway` 路由，它们记录在官方文档的其他章节中。

## 网关覆盖率

- **事件：** 全部 **79** 个已文档化的网关事件都有对应的处理器和类型化事件类。
  其中包括 `CHANNEL_INFO`、`VOICE_CHANNEL_STATUS_UPDATE`、
  `VOICE_CHANNEL_START_TIME_UPDATE`，以及音效板、订阅、投票和速率限制相关事件。
- **操作码：** 已实现 `0`–`4`、`6`–`11`、`31` 和 `43`，包括 Request Soundboard Sounds
  与 Request Channel Info。
- **语音操作码：** 已实现 `0`–`9`、`11`、`13`、`15`，以及 DAVE 操作码 `21`–`31`。
- **Intents（意图）：** 所有已文档化的 intents 均已建模，包括特权 intents。
  特权 intents 仍需在 Developer Portal 中申请批准。

## 尚未完成的功能

以下内容在
[`API_COVERAGE.md`](https://github.com/tangsan1337/XuanQiao/blob/master/API_COVERAGE.md) 中跟踪，
且不宣称已完成：

| 领域 | 状态 | 详情 |
|---|---|---|
| 语音/DAVE 线上互操作性 | Missing (release checklist) | 需要两个真实客户端、一个测试公会以及 token 访问权限。单元测试无法证明与 SFU 的互操作性。 |
| 视频 / Go Live | Missing | DAVE 可以保护视频帧，但媒体平面中没有视频传输管线。 |
| 语音恢复 | Implemented (live verification pending) | 操作码 7 复用原有的 `session_id`、token、`seq_ack`、SSRC、传输密钥、DAVE 组和播放器；若恢复被拒绝，则回退到全新的 identify。 |
| libdave 的 epoch / 隐私码 | Partially implemented | XuanQiao 使用的官方 libdave C API 不暴露 epoch 或隐私码数据；`davey` 后端提供的内容更多。 |
| 公会级角色连接 | Blocked by Discord | 官方文档中没有这些路由，因此没有经过验证的契约可用于实现。 |
| Lobby、RPC、Social commerce | Not Applicable | 这些属于 Social SDK / 本地客户端 API，而非机器人 API。 |

## Discord 允许的范围

本审计还会检查已实现的接口是否被允许用于应用。开发者服务条款与开发者政策托管在
外部的 `support-dev.discord.com`；官方 API 文档则重申了对机器人框架至关重要的限制：

- **机器人账号是受支持的自动化模型。** 机器人使用 bot token 认证，并以 `APP` 用户
  的形式出现。禁止使用 self-bot：OAuth2 文档指出，开发者不得在 OAuth2/bot API 之外
  自动化普通用户账号。
- **以用户身份执行的操作需要 OAuth2。** 只有通过具备相应 scope 的 OAuth2 bearer
  token 才允许代表用户行事。不得将 bot token 用于仅限用户的端点。
- **应用标识配置需要双方参与。** bot token 标识应用本身，而目标用户必须已通过
  `application_identities.write` OAuth2 scope 授权该应用。
- **应用不能参与投票。** 投票资源文档中已明确说明这一点。
- **特权 intents 需要批准。** `GUILD_MEMBERS`、`GUILD_PRESENCES` 和
  `MESSAGE_CONTENT` 必须在 Developer Portal 中启用并获得批准。
- **必须遵守速率限制。** XuanQiao 实现了感知桶的速率限制、全局速率限制处理以及
  重试/退避；不允许绕过限制。
- **不得依赖未文档化的端点。** 因此，尽管第三方表格提到公会级角色连接路由，
  这些路由并未实现。
- **禁止垃圾信息、群发私信或滥用平台。** 这些是违反政策的行为，与 API 接口无关；
  框架不会提供绕过 Discord 防护机制的辅助工具。

以下官方能力已实现，且允许机器人使用：

- REST 与网关，包含全部已文档化的事件和操作码。
- 交互、应用命令、组件、模态框和 Webhook，包括 Components V2 以及仅限模态框的类型
  （`Label`、文件上传、单选/复选组、复选框）。
- 语音网关 v8、UDP/RTP、Opus、传输加密以及 DAVE E2EE。
- 变现功能（SKU、权益、订阅）。
- 音效板、邀请目标用户、应用表情以及应用标识配置。
- 计算权限端点与公开公会小部件。

## 结论

XuanQiao (玄桥) 覆盖了完整的、面向机器人的已文档化 REST 接口，全部已文档化的网关
事件与操作码，以及完整的语音控制/媒体栈。其余项目要么对机器人不可用，要么已被明确
废弃，要么因文档缺失而被阻塞，要么需要无法在单元测试环境中执行的线上互操作性测试。
