# Rate limits

XuanQiao implements Discord's bucket-based rate limits: requests are grouped into
buckets per route and major parameter (channel, guild, webhook, interaction), and the
client waits locally instead of receiving `429` responses.

## How it works

The REST client asks a [`RESTBucketManager`](../reference/impl/buckets.md) for the bucket
that owns a route, and waits for it before sending the request. Bucket state comes from
Discord's `X-RateLimit-*` headers:

- `X-RateLimit-Bucket` — the bucket hash, which identifies the limit;
- `X-RateLimit-Limit` — requests allowed in the current window;
- `X-RateLimit-Remaining` — requests left in the window;
- `X-RateLimit-Reset-After` — seconds until the window resets.

Unknown routes are treated conservatively until Discord tells the client their real
bucket. Stale buckets are garbage collected in the background.

## `429` responses

When Discord still returns `429`, the client reads `retry_after` and backs off:

- global rate limits pause the whole client, and are logged as errors;
- route limits pause only that bucket;
- a response without `retry_after` (typically a Cloudflare block) raises
  `HTTPResponseError` immediately.

If the requested wait is longer than the configured limit, no waiting happens and
`RateLimitTooLongError` is raised instead:

```python
import xuanqiao

try:
    await bot.rest.create_message(channel, "hello")
except xuanqiao.RateLimitTooLongError as exc:
    print(exc.retry_after, exc.route, exc.is_global)
```

## Configuration

| Option | Default | Where |
| --- | --- | --- |
| `max_rate_limit` | `300.0` | `GatewayBot`, `RESTBot`, `RESTClientImpl` |
| `max_retries` | `3` | Retries for connection errors and `5xx` (maximum `5`) |

```python
import xuanqiao

bot = xuanqiao.GatewayBot("TOKEN", max_rate_limit=60.0, max_retries=5)
```

Lower `max_rate_limit` when you prefer a failure over a long stall, for example in a
web request that must answer quickly. Raising it lets the client wait through longer
Discord-imposed limits.

## Retries vs rate limits

Rate limits are cooperative throttling: the client knows how long to wait and does so
before sending. Retries happen after a failure:

- `500`, `502`, `503` and `504` responses;
- connection errors and timeouts.

Retries are capped by `max_retries`, back off between attempts and never bypass rate
limits. `429` responses are not counted as retries; they are handled by the bucket
manager and the request is re-sent after the wait.

## Reusable limiters

[`xuanqiao.impl.rate_limits`](../reference/impl/rate_limits.md) contains the primitives
used by the REST client and by Arc's command concurrency limits:

| Class | Behaviour |
| --- | --- |
| `BurstRateLimiter` | Allows a burst, then waits for tokens to replenish. |
| `WindowedBurstRateLimiter` | Reset-based version used by REST buckets. |
| `ManualRateLimiter` | Throttled and unlocked manually, for externally-driven limits. |
| `ExponentialBackOff` | Iterator producing growing delays, with `reset()`. |

They are useful when you call a third-party API through the same event loop and want to
share the back-off behaviour:

```python
from xuanqiao.impl.rate_limits import WindowedBurstRateLimiter

limiter = WindowedBurstRateLimiter("my-api", period=1.0, max_rate=10)
await limiter.acquire()
await call_my_api()
```

See [`xuanqiao.api.rest.TokenStrategy`](../reference/api/rest.md) and
[REST](../rest/index.md) for the request pipeline.
