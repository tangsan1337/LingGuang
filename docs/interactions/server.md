# Interaction server

REST-based applications receive interactions as HTTPS `POST` requests from Discord instead
of over the gateway. XuanQiao ships an `aiohttp`-based implementation that verifies each
request and dispatches it to typed listeners.

Install the server extra for Ed25519 signature verification:

```bash
pip install "xuanqiao[server]"
```

## Starting a REST bot

```python
import xuanqiao

bot = xuanqiao.RESTBot("TOKEN")
bot.run()
```

`RESTBot` extends [`xuanqiao.api.interaction_server.InteractionServer`](../reference/api/interaction_server.md):
it exposes `start`, `run`, `join`, `close`, `on_interaction`, `get_listener` and
`set_listener`. The default implementation is
[`xuanqiao.impl.interaction_server.InteractionServer`](../reference/impl/interaction_server.md).

`run()` starts the server, blocks until it is closed and then shuts it down. For more
control use the coroutine form:

```python
import asyncio

import xuanqiao


async def main() -> None:
    bot = xuanqiao.RESTBot("TOKEN")
    await bot.start(host="0.0.0.0", port=8080)
    await bot.join()


asyncio.run(main())
```

`start` accepts the usual `aiohttp` server options: `host` (one host or a sequence),
`port`, `backlog`, `reuse_address`, `reuse_port`, an existing `socket`, `ssl_context` for
HTTPS and `shutdown_timeout` for graceful shutdown. `host`, `port` and `path` are optional;
pass a `path` to listen on a Unix domain socket instead.

## Verifying requests

Discord signs every request. The server checks the `X-Signature-Ed25519` and
`X-Signature-Timestamp` headers against the application's public key, and answers `401`
when the signature is invalid.

The public key is passed to the bot as hex, or fetched from Discord over REST on startup
when omitted:

```python
bot = xuanqiao.RESTBot("TOKEN", public_key="a1b2c3...")
```

Fetching happens lazily when the server starts, so the bot token must be valid and have
access to the application. Pass the key explicitly behind a proxy or when the token is
refreshed by a `TokenStrategy`.

## Listeners

Listeners are registered per interaction type. A listener receives the parsed
interaction and returns a response builder:

```python
import xuanqiao

bot = xuanqiao.RESTBot("TOKEN")


async def on_command(interaction: xuanqiao.CommandInteraction) -> xuanqiao.api.InteractionMessageBuilder:
    return interaction.build_response().set_content("pong")


bot.set_listener(xuanqiao.CommandInteraction, on_command, replace=True)
```

The server dispatches `CommandInteraction`, `AutocompleteInteraction`,
`ComponentInteraction` and `ModalInteraction`. An interaction with no registered listener
is acknowledged with `501`; an unknown interaction type is ignored. If a listener returns
`None`, the server returns `204`.

With Arc you do not register listeners yourself: `arc.RESTClient(bot)` installs its own
listeners for commands and autocomplete and then routes them through the command
framework. See [Commands](../commands/index.md).

## Deployment

Discord requires a public HTTPS endpoint, so run the server behind a reverse proxy
(nginx, Caddy, Cloudflare Tunnel) or pass `ssl_context` directly:

```python
import ssl

context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
context.load_cert_chain("fullchain.pem", "privkey.pem")
await bot.start(host="0.0.0.0", port=8443, ssl_context=context)
```

The proxy must forward the request body unchanged and preserve the two signature headers.
The interaction endpoint is always `/`; configure the proxy path accordingly.

Set the endpoint in the Discord Developer Portal under **Interactions Endpoint URL**.
Discord validates it by sending a `PING`, which the server answers automatically.

## Health and shutdown

The server keeps an internal close event. `await bot.close()` stops accepting connections,
waits up to `shutdown_timeout` for in-flight requests, and runs the bot's shutdown
callbacks. `await bot.join()` waits until that happens, and `bot.is_alive` reports the
current state, which is convenient for orchestrators.
