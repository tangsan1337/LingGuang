# 交互服务器

基于 REST 的应用以 HTTPS `POST` 请求的形式从 Discord 接收交互，而不是通过网关。
XuanQiao (玄桥) 提供了基于 `aiohttp` 的实现，它会校验每个请求，并将其分发给类型化的
监听器。

安装 server extra 以进行 Ed25519 签名校验：

```bash
pip install "xuanqiao[server]"
```

## 启动 REST 机器人

```python
import xuanqiao

bot = xuanqiao.RESTBot("TOKEN")
bot.run()
```

`RESTBot` 继承自
[`xuanqiao.api.interaction_server.InteractionServer`](https://tangsan1337.github.io/XuanQiao/reference/api/interaction_server/)：
它提供 `start`、`run`、`join`、`close`、`on_interaction`、`get_listener` 和
`set_listener`。默认实现是
[`xuanqiao.impl.interaction_server.InteractionServer`](https://tangsan1337.github.io/XuanQiao/reference/impl/interaction_server/)。

`run()` 会启动服务器、阻塞直到其关闭，然后将其关闭。如需更精细的控制，请使用协程形式：

```python
import asyncio

import xuanqiao


async def main() -> None:
    bot = xuanqiao.RESTBot("TOKEN")
    await bot.start(host="0.0.0.0", port=8080)
    await bot.join()


asyncio.run(main())
```

`start` 接受常见的 `aiohttp` 服务器选项：`host`（单个主机或一个序列）、`port`、
`backlog`、`reuse_address`、`reuse_port`、已有的 `socket`、用于 HTTPS 的 `ssl_context`
以及用于优雅关闭的 `shutdown_timeout`。`host`、`port` 和 `path` 都是可选的；传入 `path`
可改为监听 Unix 域套接字。

## 校验请求

Discord 会为每个请求签名。服务器使用应用的公钥检查 `X-Signature-Ed25519` 和
`X-Signature-Timestamp` HTTP 头，并在签名无效时返回 `401`。

公钥以十六进制形式传给机器人；如果省略，则在启动时通过 REST 从 Discord 获取：

```python
bot = xuanqiao.RESTBot("TOKEN", public_key="a1b2c3...")
```

获取过程在服务器启动时惰性执行，因此机器人 token 必须有效并且有权访问该应用。在代理
之后或 token 由 `TokenStrategy` 刷新时，请显式传入密钥。

## 监听器

监听器按交互类型注册。监听器接收解析后的交互，并返回响应构建器：

```python
import xuanqiao

bot = xuanqiao.RESTBot("TOKEN")


async def on_command(interaction: xuanqiao.CommandInteraction) -> xuanqiao.api.InteractionMessageBuilder:
    return interaction.build_response().set_content("pong")


bot.set_listener(xuanqiao.CommandInteraction, on_command, replace=True)
```

服务器会分发 `CommandInteraction`、`AutocompleteInteraction`、`ComponentInteraction` 和
`ModalInteraction`。没有注册监听器的交互会以 `501` 确认；未知的交互类型会被忽略。如果
监听器返回 `None`，服务器返回 `204`。

使用 Arc 时无需自行注册监听器：`arc.RESTClient(bot)` 会为命令和自动补全安装自己的
监听器，然后通过命令框架进行路由。参见[命令](../commands/index.md)。

## 部署

Discord 要求公开的 HTTPS 端点，因此请将服务器运行在反向代理（nginx、Caddy、
Cloudflare Tunnel）之后，或直接传入 `ssl_context`：

```python
import ssl

context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
context.load_cert_chain("fullchain.pem", "privkey.pem")
await bot.start(host="0.0.0.0", port=8443, ssl_context=context)
```

代理必须原样转发请求体，并保留两个签名 HTTP 头。交互端点始终为 `/`；请相应配置代理
路径。

在 Discord Developer Portal 的 **Interactions Endpoint URL** 中设置该端点。Discord
会通过发送 `PING` 来验证它，服务器会自动应答。

## 健康检查与关闭

服务器维护一个内部关闭事件。`await bot.close()` 会停止接受连接，等待正在处理的请求
至多 `shutdown_timeout`，并运行机器人的关闭回调。`await bot.join()` 会等待这一过程完成，
`bot.is_alive` 报告当前状态，便于编排系统使用。
