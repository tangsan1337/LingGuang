# REST

XuanQiao implements the Discord HTTP API v10. Requests are rate-limit aware, retried on
transient failures and deserialised into the same models the gateway returns.

The REST client of a bot is available as `bot.rest`:

```python
import xuanqiao

bot = xuanqiao.GatewayBot("TOKEN")
me = await bot.rest.fetch_my_user()
```

With Arc, use `client.app.rest` (the gateway client proxies `client.cache`, not `rest`):

```python
from xuanqiao import arc

client = arc.GatewayClient(bot)
me = await client.app.rest.fetch_my_user()
```

The interface is [`xuanqiao.api.rest.RESTClient`](../reference/api/rest.md); the default
implementation is [`xuanqiao.impl.rest.RESTClientImpl`](../reference/impl/rest.md).

## Token authentication

`GatewayBot` and `RESTBot` accept either a bot token or a `TokenStrategy`:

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

A strategy is responsible for acquiring a token, refreshing it before it expires and
invalidating it after a `401`. Implement
[`xuanqiao.api.rest.TokenStrategy`](../reference/api/rest.md) for custom flows.

## Pagination

Endpoints that can return many objects return a
[`LazyIterator`](../reference/iterators.md) instead of a coroutine. Nothing is fetched
until you iterate, and more pages are requested on demand:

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

`fetch_pins`, `fetch_reactions_for_emoji` and `fetch_my_guilds` work the same way.
Iterators are single-use; call the method again to restart.

## Errors

Every non-2xx response raises a subclass of
[`xuanqiao.errors.HTTPResponseError`](../reference/errors.md) with `url`, `status`,
`headers`, `raw_body`, `message` and Discord's `code`:

| Status | Exception |
| --- | --- |
| `400` | `BadRequestError` |
| `401` | `UnauthorizedError` |
| `403` | `ForbiddenError` |
| `404` | `NotFoundError` |
| `5xx` | `InternalServerError` |

Responses with a rate-limit wait longer than `max_rate_limit` raise
`RateLimitTooLongError` before waiting. See [Rate limits](../rate-limits/index.md).

```python
import xuanqiao

try:
    await bot.rest.fetch_channel(123)
except xuanqiao.NotFoundError:
    ...
```

## Retries

`max_retries` (default `3`, maximum `5`) controls how many times a request is retried
after a connection error or a `500`, `502`, `503` or `504` response. Retries use the
client's HTTP settings and back off between attempts; rate-limited requests are handled
separately by the bucket manager.

```python
bot = xuanqiao.GatewayBot("TOKEN", max_retries=5, max_rate_limit=60.0)
```

## Attachments

Outgoing files are described with [`xuanqiao.files`](../reference/files.md):

```python
import xuanqiao

await bot.rest.create_message(
    channel,
    "Report attached",
    attachment=xuanqiao.File("report.csv"),
)
```

`File` reads from disk, `URL` downloads a web resource and `Bytes` wraps an in-memory
buffer. All of them implement `Resource`, so they can be passed wherever a REST method
expects an attachment.

## Settings

HTTP behaviour is configured with
[`xuanqiao.impl.config.HTTPSettings`](../reference/impl/config.md) and
[`xuanqiao.impl.config.ProxySettings`](../reference/impl/config.md):

```python
import xuanqiao
from xuanqiao.impl import config

bot = xuanqiao.GatewayBot(
    "TOKEN",
    http_settings=config.HTTPSettings(timeouts=config.HTTPTimeoutSettings(total=30.0)),
    proxy_settings=config.ProxySettings(url="http://127.0.0.1:8080"),
)
```
