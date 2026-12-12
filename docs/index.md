# XuanQiao documentation

XuanQiao (玄桥) is a strictly typed, async-first Discord framework for Python.

- [Architecture](architecture/overview.md) — how the core, command framework and voice
  subsystem fit together.
- [API reference](api/index.md) — public entry points.
- [API reference: modules](reference/api/rest.md) — generated per-module reference for
  every public module, built from docstrings.
- [Components and modals](components/index.md) — every Components V2 builder,
  message/modal examples, limits and the standalone visual builder.
- [REST](rest/index.md) — HTTP client, auth, pagination, errors, retries and files.
- [Cache](cache/index.md) — components, settings, views and cache invalidation.
- [Rate limits](rate-limits/index.md) — buckets, `429` handling and retry policy.
- [Interaction server](interactions/server.md) — REST-based apps, signatures and
  deployment.
- [Gateway](gateway/index.md) — gateway lifecycle, intents, sharding and events.
- [Voice gateway](gateway/voice.md) — voice WebSocket v8, heartbeats and DAVE signalling.
- [Commands](commands/index.md) — slash/message/user commands, options, hooks, plugins.
- [Voice](voice/index.md) — UDP/RTP, encryption, audio engine and DAVE.
- [Development](development/setup.md) — local setup, testing, type checking and the CLI,
  including [hot reload](development/hot-reload.md).
- [Compatibility](compatibility/index.md) — Discord API coverage and known gaps.
- [Contact](contact.md) — author, maintainer and support channels.

The authoritative feature matrix lives in
[`API_COVERAGE.md`](https://github.com/tangsan1337/XuanQiao/blob/master/API_COVERAGE.md).

## Author and maintainer

**XuanQiao (玄桥)** is created and maintained by **TangSan**.

- **Author & Maintainer:** TangSan
- **GitHub:** https://github.com/tangsan1337
- **Discord:** tangsan1337
- **Telegram:** [@tangsan1337](https://t.me/tangsan1337)
- **Email:** [danya.fominix@yandex.ru](mailto:danya.fominix@yandex.ru)

See [Contact](contact.md) for the full support and security policy.
