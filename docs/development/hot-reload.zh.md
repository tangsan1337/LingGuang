# 热重载

XuanQiao 可以在机器人运行时重新加载 Arc 扩展。网关连接、缓存和语音连接保持存活，
因此修改命令无需重新连接。

热重载适用于通过 [`Client.load_extension`](../api/index.md) 或
[`Client.load_extensions_from`](../api/index.md) 加载的模块。扩展之外的代码不会在进程内
重新加载；`xuanqiao dev` 则会重启整个进程。

## 安装

```bash
pip install "xuanqiao[dev]"
```

该扩展会安装 [`watchfiles`](https://github.com/samuelcolvin/watchfiles)，这是唯一的额外
依赖。`xuanqiao.arc.dev` 会延迟导入它，因此框架其余部分在没有该扩展时也能正常工作；
当它缺失时，`enable_hot_reload` 和 `xuanqiao dev` 会抛出 `RuntimeError`。

## CLI

```bash
xuanqiao dev bot.py --extensions extensions --guild-id 123456789012345678
```

`xuanqiao dev` 通过 `runpy` 运行入口点，对创建的第一个 `arc.Client` 实例启用热重载，
并监视选定的目录。选项：

| 选项 | 默认值 | 说明 |
| --- | --- | --- |
| `app` | — | 机器人入口点的路径，例如 `bot.py`。 |
| `--extensions DIR` | 包含 `app` 的目录 | 要监视的目录。重复该标志可监视多个目录。 |
| `--guild-id ID` | 无 | 重载后在指定服务器中注册每条命令。 |
| `--debounce SECONDS` | `0.3` | 用于将快速连续保存合并为一次重载的延迟。 |
| `--no-sync` | 关闭 | 重载后不同步命令。 |
| `--no-restart` | 关闭 | 对于扩展之外的更改不重启进程。 |
| `--no-new-extensions` | 关闭 | 不自动加载新的扩展文件。 |
| `--poll` | 关闭 | 轮询文件系统，而不使用操作系统的更改通知。 |

当被监视的 `.py` 文件发生更改且它不属于已加载的扩展时（例如入口点或配置模块），进程
会自动重启。客户端会先被关闭，因此关闭钩子和连接池会在进程被替换前运行。只有入口点
创建的第一个客户端会被管理；如需更多客户端，请通过 [`enable_hot_reload`](#library-api)
手动创建。

运行 `xuanqiao` 或 `xuanqiao info` 可打印包和解释器信息。完整的 CLI 参考见
[命令行界面](cli.md)。

## 库 API {#library-api}

```python
import xuanqiao.arc as arc

from mybot import bot

client = arc.GatewayClient(bot)
client.load_extensions_from("extensions")

arc.dev.enable_hot_reload(
    client,
    paths=["extensions"],
    debounce=0.3,
    guild_id=123456789012345678,
    sync_commands=True,
)
client.start()
```

[`enable_hot_reload`](../api/index.md) 会在启动钩子中启动监视器；如果客户端已经启动，
则立即启动。它返回一个 `HotReloadHandle`：

```python
handle = arc.dev.enable_hot_reload(client, paths=["extensions"])
handle.stop()          # stop watching
# await handle.wait()  # wait until the watcher task ends
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `paths` | 当前目录下的 `extensions/` | 要监视的目录。 |
| `debounce` | `0.3` | 最后一次更改与重载之间的秒数。 |
| `guild_id` | `None` | 重载后将每条命令同步到该服务器。 |
| `sync_commands` | `True` | 每次成功重载后同步命令。 |
| `restart_on_unknown` | `False` | 当更改的文件不属于已加载扩展时重新执行进程。 |
| `restart_argv` | `[sys.executable, *sys.argv]` | 用于重启的参数列表。 |
| `load_new_extensions` | `True` | 加载声明了 `@arc.loader` 的新文件。 |
| `force_polling` | `False` | 轮询更改，而不使用操作系统通知。 |

如果未安装 `watchfiles`，或被监视的路径不存在，`enable_hot_reload` 会抛出
`RuntimeError`。

## 监视范围

只有位于被监视目录中、且同时位于当前工作目录下的 `.py` 文件才会被考虑；请从项目根目录
运行机器人。模块名由相对于工作目录的路径推导得出，`__init__.py` 映射到其所属包。

以下目录会被忽略：`.git`、`.hg`、`.nox`、`.pytest_cache`、`.venv`、`__pycache__`、
`node_modules`、`site-packages` 和 `venv`。`.pyc` 和 `.pyo` 文件同样会被忽略。

更改的文件会匹配到拥有它的扩展：

- 扩展自身的模块及其子模块，例如 `extensions.music.*`；
- 在该扩展的加载器运行期间导入的任何项目模块，保存在按扩展划分的模块集合中。

所有拥有者会一起重载：每个拥有者先被卸载，随后再被加载，因此多个扩展共享的辅助模块会被
清除并只导入一次，所有扩展继续使用同一个模块对象。

在被监视目录内保存新文件时，如果它声明了 `@arc.loader` 回调，就会作为扩展加载。系统会
解析文件以查找装饰器，绝不会为了检查而导入它，因此配置或辅助文件不会意外运行应用代码。
传入 `load_new_extensions=False` 或 `--no-new-extensions` 可禁用此行为。

删除本身就是一个已加载扩展的文件会卸载它并移除其命令。删除辅助文件或子模块会重载拥有
它的扩展；如果代码仍然导入缺失的文件，就会优雅地失败。

当 `restart_on_unknown=True`（CLI 默认值）时，不匹配任何扩展的更改会重新执行进程。使用
默认值 `False` 时，该更改会被忽略。

## 重载内容

当扩展加载器运行时，XuanQiao 会记录它注册的一切：

- 插件，以及它们拥有的所有命令和监听器；
- 通过 `client.include` 或 `client.include_slash_group` 直接添加的命令；
- 通过 `client.subscribe` / `client.listen` 建立的事件订阅；
- 通过 `client.set_type_dependency` 设置的类型依赖；
- 通过 `client.create_task` 创建的任务；
- 加载器导入的项目模块。

重载时，旧的注册会被移除，模块及其私有辅助模块会从 `sys.modules` 中清除，过期的字节码
会被删除，然后模块被重新导入并加载。`@arc.unloader` 回调是可选的。

如果存在 `@arc.unloader`，它仍会被调用。请用它处理跟踪机制无法知晓的资源，例如关闭
数据库连接池或刷新文件：

```python
@arc.unloader
def unload(client: arc.GatewayClient) -> None:
    client.remove_plugin(plugin)
    client.get_type_dependency(Database).close()
```

如果没有被跟踪的状态，也没有卸载器，`unload_extension` 会抛出 `ExtensionUnloadError`。
加载一个已加载的扩展会抛出 `ExtensionLoadError`。

## 手动重载

也可以不使用监视器直接重载：

```python
client.reload_extension("extensions.music")

# Reload several extensions and their shared helper in one pass:
client.reload_extensions(
    ["extensions.music", "extensions.queue"],
    modules=["shared.database"],
)
```

`reload_extension` 和 `reload_extensions` 会在卸载任何内容之前先编译当前源码。如果某个
模块未被加载，则直接加载它。只有属于被重载扩展的模块会被清除；仍被另一个已加载扩展使用
的模块会被保留，以便两者继续共享同一个模块对象。

## 命令同步

重载后，当启用 `sync_commands` 时，监视器会同步命令：

- 指定 `guild_id` 时，每条命令都会注册到该服务器；已经注册的全局命令保持不变。服务器
  命令会立即更新。
- 未指定 `guild_id` 时，执行普通的全局同步。命令代码会立即更新，但 Discord 可能在一段
  时间内继续返回旧的名称、描述和选项。

如果你只修改了命令体且不希望请求 REST API，请设置 `sync_commands=False` 或传入
`--no-sync`。在该模式下，Discord 会保留先前的命令定义，直到下一次同步。

如需手动同步，例如在手动重载之后：

```python
await client.resync_commands()
await client.resync_commands(guild=123456789012345678)
```

## 失败处理

在卸载任何内容之前，扩展的每个源文件都会被编译。批量重载是全有或全无的：如果任一拥有
者存在语法错误，监视器会改为逐个重载拥有者，从而报告出错的文件，同时其他扩展仍会更新。

如果新模块在导入或加载过程中失败，已部分注册的状态会被回滚，扩展保持卸载状态，错误会被
记录到日志。修复文件后再次保存即可重试；进程会继续运行。重载错误按扩展分别捕获，因此
一个出错的扩展不会让监视器停止。

## 限制

- 重载会替换插件对象。存储在插件属性中的状态会丢失；请将状态放在依赖、缓存或外部存储
  中。
- 模块级资源（连接池、HTTP 会话）会被重新创建。请在 `@arc.unloader` 中关闭它们。
- 用户定义的类在重载后会获得新的身份，因此针对重载前创建的实例进行 `isinstance` 检查会
  失败。这对错误处理器中的自定义异常类很重要。
- 客户端级设置（错误处理器、区域设置提供者、客户端级钩子）不会被回滚。请在入口点中统一
  配置一次。
- 正在执行中的命令调用会在旧的代码对象上完成。新事件使用新的插件。
- 当前工作目录之外的文件以及非 `.py` 文件永远不会被重载。

## 故障排查

| 症状 | 原因 |
| --- | --- |
| 提到 `watchfiles` 的 `RuntimeError` | 安装该扩展：`pip install "xuanqiao[dev]"`。 |
| 提到缺失路径的 `RuntimeError` | `paths` 条目或 `--extensions` 目录有误。 |
| 保存没有任何效果 | 文件位于被监视目录之外、工作目录之外、不是 `.py` 文件，或位于被忽略的目录中。 |
| 在网络驱动器、Docker 或 WSL 中保存没有任何效果 | 操作系统通知未能送达；传入 `--poll` 或 `force_polling=True`。 |
| 每次保存都会重启进程 | 文件不属于已加载的扩展；修正导入路径或传入 `--no-restart`。 |
| 新的扩展文件被忽略 | 它没有 `@arc.loader` 回调，或设置了 `--no-new-extensions`。 |
| 旧代码仍在运行 | 新代码抛出了语法或导入错误；检查日志，旧版本仍处于活动状态。 |
| Discord 显示旧的命令名称 | 同步被禁用，或全局同步尚未传播；请使用 `--guild-id`。 |
