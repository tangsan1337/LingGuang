# API 参考

公共 API 与包的布局保持一致。

## 顶层

```python
import xuanqiao as xq
```

`xuanqiao` 重新导出 Discord 模型、事件、intents（意图）、权限以及实现类
（`GatewayBot`、`RESTBot`、`RESTClientImpl` 等）。

较新的相关资源：

- `xuanqiao.soundboard.SoundboardSound` —— 默认音效板与公会音效板音效，
  提供 `make_url()` 用于获取 CDN 上的 MP3/OGG 文件。
- `xuanqiao.monetization.Subscription` —— 应用订阅及其状态。
- `xuanqiao.invites.InviteTargetUsersJobStatus` —— 异步 CSV 目标用户任务的状态。
- `xuanqiao.application_identity.ApplicationIdentity` —— Discord 用户与外部账号之间的
  关联，另含 `ApplicationIdentityProfile`、`ProfileData`、`PrimaryProfileData`
  以及游戏统计小部件使用的动态字段模型。
- `xuanqiao.guilds.GuildWidgetSnapshot` —— 由 `GET /guilds/{guild}/widget.json`
  返回的公开公会小部件，其中包含 `GuildWidgetChannel` 和 `GuildWidgetMember`。
  `GuildWidget` 仍然是该小部件的*设置*对象。
- `fetch_guild_widget_image` 从 `GET /guilds/{guild}/widget.png` 返回原始 PNG 字节。

`RESTClient` 提供对应的方法，相应的网关事件位于 `xuanqiao.events`。

## 语音

```python
from xuanqiao.voice import VoiceConnectionImpl, VoiceGateway, DaveConfig
from xuanqiao.voice.audio import AudioPlayer, FFmpegSource, PCMFileSource
from xuanqiao.voice.dave import LibdaveBackend, DaveyBackend
```

- `xuanqiao.voice.errors` —— 语音专用异常。
- `xuanqiao.voice.events` —— `VoiceReadyEvent`、`VoiceSpeakingUpdateEvent`、
  `VoiceClientConnectEvent`、`VoiceClientDisconnectEvent`、`VoiceDaveStateEvent`。
- `xuanqiao.voice.encryption` —— `EncryptionMode`、`TransportEncryption`、
  `negotiate_mode`。
- `xuanqiao.voice.rtp` —— `RTPPacket`、`parse_rtp`。
- `xuanqiao.voice.udp` —— `VoiceUDP`。

用法参见[语音](../voice/index.md)。

## 组件

```python
import xuanqiao as xq

container = xq.impl.ContainerComponentBuilder(
    components=[xq.impl.TextDisplayComponentBuilder(content="Hello")],
)
await ctx.respond(components=[container], flags=xq.MessageFlag.IS_COMPONENTS_V2)
```

`xuanqiao.components` 包含接收到的模型和 `ComponentType` 枚举；
`xuanqiao.impl` 包含全部 23 种组件类型的构建器，其中包括
`Label`、`File Upload`、`Radio Group`、`Checkbox Group`、`Checkbox`、
`Collapsible`、`Overflow Menu`、`Menu Action Item` 和 `Color Picker`。
完整的构建器指南见[组件与模态框](../components/index.md)，独立的可视化构建器见
[`docs/components/components_builder.html`](https://tangsan1337.github.io/XuanQiao/components/components_builder.html)。

## 命令

```python
import xuanqiao.arc as arc
```

`arc.GatewayClient`、`arc.RESTClient`、`arc.slash_command`、`arc.message_command`、
`arc.user_command`、`arc.plugin`、`arc.loader`、`arc.inject`。

参见[命令](../commands/index.md)。

### 扩展与重载

- `Client.load_extension(path)` 与
  `Client.load_extensions_from(dir_path, recursive=False)`。
- `Client.reload_extension(path, *, modules=())` —— 卸载扩展，从 `sys.modules` 中清除
  该模块及其私有辅助模块，然后重新导入并加载。
- `Client.reload_extensions(paths, *, modules=())` —— 一次重载多个扩展，使共享的
  辅助模块只导入一次，并被所有扩展复用。
- `Client.unload_extension(path)` —— 如果 XuanQiao 已跟踪该扩展的注册项，
  则 `@arc.unloader` 回调是可选的。
- `Client.resync_commands(*, guild=None)` —— 全局同步命令，或将所有命令强制同步到
  单个公会。
- `arc.dev.enable_hot_reload(...)` —— 监视目录并重载扩展；返回
  `arc.dev.HotReloadHandle`，提供 `start()`、`stop()` 和 `wait()`。

关于监视器、命令行参数和限制，参见[热重载](../development/hot-reload.md)以及
[CLI](../development/cli.md)。

## 自动生成的模块参考

`docs/reference/` 为每个公共模块保留一页，并按模型、API 协议、实现、语音、交互和 Arc
分组。每页都是一行简短的 `mkdocstrings` 指令，因此类型注解、签名与 docstring 都直接
从源码渲染。这些页面与其他文档一起提交在仓库中；添加公共模块时，请添加对应页面并在
`docs/reference/SUMMARY.md` 中登记。

可以从 [`xuanqiao.api.rest`](https://tangsan1337.github.io/XuanQiao/reference/api/rest/)、
[`xuanqiao.channels`](https://tangsan1337.github.io/XuanQiao/reference/channels/) 或
[`xuanqiao.arc.client`](https://tangsan1337.github.io/XuanQiao/reference/arc/client/) 开始阅读。
该参考只有英文版，因为它由 docstring 渲染而成。

## 构建文档

`docs/` 包含手写的参考文档。每个公共模型、构建器和 REST 方法上的 docstring 都是
事实来源。`docs` 附加依赖会安装 `mkdocstrings`，以便在需要时添加生成的页面：

```bash
pip install -e ".[docs]"
mkdocs serve
```
