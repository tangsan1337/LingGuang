# 速率限制

XuanQiao (玄桥) 实现了 Discord 基于桶的速率限制：请求按路由和主要参数（频道、服务器、
Webhook、交互）归入不同的桶，客户端在本地等待，而不会收到 `429` 响应。

## 工作原理

REST 客户端向 [`RESTBucketManager`](https://tangsan1337.github.io/XuanQiao/reference/impl/buckets/) 查询负责某条路由的桶，
并在发送请求前等待该桶。桶的状态来自 Discord 的 `X-RateLimit-*` HTTP 头：

- `X-RateLimit-Bucket` — 桶哈希，用于标识该限制；
- `X-RateLimit-Limit` — 当前窗口允许的请求数；
- `X-RateLimit-Remaining` — 窗口内剩余的请求数；
- `X-RateLimit-Reset-After` — 距离窗口重置的秒数。

在 Discord 告知客户端真实桶之前，未知路由会按保守策略处理。过期桶会在后台被垃圾回收。

## `429` 响应

当 Discord 仍然返回 `429` 时，客户端会读取 `retry_after` 并退避：

- 全局限速会暂停整个客户端，并以错误级别记录日志；
- 路由限速只暂停该桶；
- 没有 `retry_after` 的响应（通常是 Cloudflare 拦截）会立即抛出
  `HTTPResponseError`。

如果请求的等待时间超过配置的限制，则不会等待，而是抛出 `RateLimitTooLongError`：

```python
import xuanqiao

try:
    await bot.rest.create_message(channel, "hello")
except xuanqiao.RateLimitTooLongError as exc:
    print(exc.retry_after, exc.route, exc.is_global)
```

## 配置

| 选项 | 默认值 | 位置 |
| --- | --- | --- |
| `max_rate_limit` | `300.0` | `GatewayBot`, `RESTBot`, `RESTClientImpl` |
| `max_retries` | `3` | 连接错误与 `5xx` 的重试次数（最大 `5`） |

```python
import xuanqiao

bot = xuanqiao.GatewayBot("TOKEN", max_rate_limit=60.0, max_retries=5)
```

当你更希望失败而不是长时间阻塞时（例如必须快速响应的 Web 请求），请降低
`max_rate_limit`。提高它可以让客户端等待 Discord 施加的更长时间限制。

## 重试与速率限制

速率限制是协作式节流：客户端知道需要等待多久，并在发送前等待。重试发生在失败之后：

- `500`、`502`、`503` 和 `504` 响应；
- 连接错误和超时。

重试受 `max_retries` 限制，会在每次尝试之间退避，且绝不会绕过速率限制。`429` 响应不计入
重试次数；它们由桶管理器处理，请求会在等待后重新发送。

## 可复用的限制器

[`xuanqiao.impl.rate_limits`](https://tangsan1337.github.io/XuanQiao/reference/impl/rate_limits/) 包含 REST 客户端和 Arc
命令并发限制所使用的基础组件：

| 类 | 行为 |
| --- | --- |
| `BurstRateLimiter` | 允许一次突发，然后等待 token 补充。 |
| `WindowedBurstRateLimiter` | 基于重置的版本，供 REST 桶使用。 |
| `ManualRateLimiter` | 手动限流和解除，用于外部驱动的限制。 |
| `ExponentialBackOff` | 产生递增延迟的迭代器，带 `reset()`。 |

当你在同一个事件循环中调用第三方 API 并希望共享退避行为时，它们很有用：

```python
from xuanqiao.impl.rate_limits import WindowedBurstRateLimiter

limiter = WindowedBurstRateLimiter("my-api", period=1.0, max_rate=10)
await limiter.acquire()
await call_my_api()
```

请求管线的更多内容参见 [`xuanqiao.api.rest.TokenStrategy`](https://tangsan1337.github.io/XuanQiao/reference/api/rest/) 和
[REST](../rest/index.md)。
