# REST

XuanQiao (玄桥) 实现了 Discord HTTP API v10。请求会感知速率限制，在临时故障时重试，并
反序列化为与网关返回的相同模型。

机器人的 REST 客户端可通过 `bot.rest` 访问：

```python
import xuanqiao

bot = xuanqiao.GatewayBot("TOKEN")
me = await bot.rest.fetch_my_user()
```

在 Arc 中使用 `client.app.rest`（网关客户端代理的是 `client.cache`，而不是 `rest`）：

```python
from xuanqiao import arc

client = arc.GatewayClient(bot)
me = await client.app.rest.fetch_my_user()
```

接口为 [`xuanqiao.api.rest.RESTClient`](https://tangsan1337.github.io/XuanQiao/reference/api/rest/)；默认实现为
[`xuanqiao.impl.rest.RESTClientImpl`](https://tangsan1337.github.io/XuanQiao/reference/impl/rest/)。

## Token 认证

`GatewayBot` 和 `RESTBot` 接受机器人 token 或 `TokenStrategy`：

```python
import xuanqiao
from xuanqiao.impl.rest import ClientCredentialsStrategy

strategy = ClientCredentialsStrategy(
    client_id=123456789012345678,
    client_secret="...",
    scopes=["applications.commands.update"],
)
bot = xuanqiao.RESTBot(strategy)
```

策略负责获取 token、在过期前刷新，并在收到 `401` 后使其失效。自定义流程请实现
[`xuanqiao.api.rest.TokenStrategy`](https://tangsan1337.github.io/XuanQiao/reference/api/rest/)。

## 分页

可能返回大量对象的端点会返回 [`LazyIterator`](https://tangsan1337.github.io/XuanQiao/reference/iterators/) 而不是协程。在你
开始迭代之前不会获取任何内容，更多分页会按需请求：

```python
async for message in bot.rest.fetch_messages(channel):
    print(message.content)

# Chain transformations, then collect everything into a list:
authors = await (
    bot.rest.fetch_messages(channel)
    .map(lambda message: message.author)
    .filter(lambda author: not author.is_bot)
    .limit(100)
    .collect()
)
```

`fetch_pins`、`fetch_reactions_for_emoji` 和 `fetch_my_guilds` 的用法相同。迭代器只能
使用一次；如需重新开始，请再次调用该方法。

## 错误

每个非 2xx 响应都会抛出 [`xuanqiao.errors.HTTPResponseError`](https://tangsan1337.github.io/XuanQiao/reference/errors/) 的
子类，带有 `url`、`status`、`headers`、`raw_body`、`message` 以及 Discord 的 `code`：

| 状态码 | 异常 |
| --- | --- |
| `400` | `BadRequestError` |
| `401` | `UnauthorizedError` |
| `403` | `ForbiddenError` |
| `404` | `NotFoundError` |
| `5xx` | `InternalServerError` |

速率限制等待时间超过 `max_rate_limit` 的响应会在等待之前抛出 `RateLimitTooLongError`。
参见[速率限制](../rate-limits/index.md)。

```python
import xuanqiao

try:
    await bot.rest.fetch_channel(123)
except xuanqiao.NotFoundError:
    ...
```

## 重试

`max_retries`（默认 `3`，最大 `5`）控制请求在连接错误或 `500`、`502`、`503`、`504` 响应
之后的重试次数。重试使用客户端的 HTTP 设置，并在每次尝试之间退避；受速率限制的请求由桶
管理器单独处理。

```python
bot = xuanqiao.GatewayBot("TOKEN", max_retries=5, max_rate_limit=60.0)
```

## 附件

发送的文件通过 [`xuanqiao.files`](https://tangsan1337.github.io/XuanQiao/reference/files/) 描述：

```python
import xuanqiao

await bot.rest.create_message(
    channel,
    "Report attached",
    attachment=xuanqiao.File("report.csv"),
)
```

`File` 从磁盘读取，`URL` 下载网络资源，`Bytes` 包装内存缓冲区。它们都实现了 `Resource`，
因此可以传给任何需要附件的 REST 方法。

## 设置

HTTP 行为通过 [`xuanqiao.impl.config.HTTPSettings`](https://tangsan1337.github.io/XuanQiao/reference/impl/config/) 和
[`xuanqiao.impl.config.ProxySettings`](https://tangsan1337.github.io/XuanQiao/reference/impl/config/) 配置：

```python
import xuanqiao
from xuanqiao.impl import config

bot = xuanqiao.GatewayBot(
    "TOKEN",
    http_settings=config.HTTPSettings(timeouts=config.HTTPTimeoutSettings(total=30.0)),
    proxy_settings=config.ProxySettings(url="http://127.0.0.1:8080"),
)
```
