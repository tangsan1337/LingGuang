# API reference

The public API matches the layout of the package.

## Top-level

```python
import xuanqiao as xq
```

`xuanqiao` re-exports the Discord models, events, intents, permissions and the
implementation classes (`GatewayBot`, `RESTBot`, `RESTClientImpl`, ...).

Relevant newer resources:

- `xuanqiao.soundboard.SoundboardSound` — default and guild soundboard sounds,
  with `make_url()` for the MP3/OGG CDN file.
- `xuanqiao.monetization.Subscription` — app subscriptions and their status.
- `xuanqiao.invites.InviteTargetUsersJobStatus` — status of the asynchronous CSV
  target-users job.
- `xuanqiao.application_identity.ApplicationIdentity` — a link between a Discord user
  and an external account, plus `ApplicationIdentityProfile`, `ProfileData`,
  `PrimaryProfileData` and the dynamic field models used by game stats widgets.
- `xuanqiao.guilds.GuildWidgetSnapshot` — the public guild widget returned by
  `GET /guilds/{guild}/widget.json`, with `GuildWidgetChannel` and
  `GuildWidgetMember`. `GuildWidget` remains the widget *settings* object.
- `fetch_guild_widget_image` returns the raw PNG bytes from
  `GET /guilds/{guild}/widget.png`.

`RESTClient` exposes matching methods, and the corresponding Gateway events are in
`xuanqiao.events`.

## Voice

```python
from xuanqiao.voice import VoiceConnectionImpl, VoiceGateway, DaveConfig
from xuanqiao.voice.audio import AudioPlayer, FFmpegSource, PCMFileSource
from xuanqiao.voice.dave import LibdaveBackend, DaveyBackend
```

- `xuanqiao.voice.errors` — voice-specific exceptions.
- `xuanqiao.voice.events` — `VoiceReadyEvent`, `VoiceSpeakingUpdateEvent`,
  `VoiceClientConnectEvent`, `VoiceClientDisconnectEvent`, `VoiceDaveStateEvent`.
- `xuanqiao.voice.encryption` — `EncryptionMode`, `TransportEncryption`,
  `negotiate_mode`.
- `xuanqiao.voice.rtp` — `RTPPacket`, `parse_rtp`.
- `xuanqiao.voice.udp` — `VoiceUDP`.

See [Voice](../voice/index.md) for usage.

## Components

```python
import xuanqiao as xq

container = xq.impl.ContainerComponentBuilder(
    components=[xq.impl.TextDisplayComponentBuilder(content="Hello")],
)
await ctx.respond(components=[container], flags=xq.MessageFlag.IS_COMPONENTS_V2)
```

`xuanqiao.components` contains the received models and `ComponentType` enum;
`xuanqiao.impl` contains the builders for all 19 Components V2 types, including
`Label`, `File Upload`, `Radio Group`, `Checkbox Group` and `Checkbox`.
See [Components and modals](../components/index.md) for the full builder guide
and [`docs/components/components_builder.html`](../components/components_builder.html) for a
standalone visual builder.

## Commands

```python
import xuanqiao.arc as arc
```

`arc.GatewayClient`, `arc.RESTClient`, `arc.slash_command`, `arc.message_command`,
`arc.user_command`, `arc.plugin`, `arc.loader`, `arc.inject`.

See [Commands](../commands/index.md).

### Extensions and reloading

- `Client.load_extension(path)` and
  `Client.load_extensions_from(dir_path, recursive=False)`.
- `Client.reload_extension(path, *, modules=())` — unload, purge the module and its
  private helpers from `sys.modules`, import and load again.
- `Client.reload_extensions(paths, *, modules=())` — reload several extensions in one
  pass, so a shared helper module is imported once and used by all of them.
- `Client.unload_extension(path)` — the `@arc.unloader` callback is optional when
  XuanQiao tracked the extension's registrations.
- `Client.resync_commands(*, guild=None)` — sync commands globally, or force every
  command into one guild.
- `arc.dev.enable_hot_reload(...)` — watch directories and reload extensions; returns an
  `arc.dev.HotReloadHandle` with `start()`, `stop()` and `wait()`.

See [Hot reload](../development/hot-reload.md) and the
[CLI](../development/cli.md) for the watcher, flags and limitations.

## Generated module reference

`docs/reference/` is generated at build time by `tools/gen_ref_pages.py` from the public
modules of the package: one page per module, grouped into models, API protocols,
implementations, voice, interactions and Arc. Each page is rendered by `mkdocstrings` from
the module docstrings, so annotations, signatures and docstrings are always in sync with
the code.

Start with [`xuanqiao.api.rest`](../reference/api/rest.md),
[`xuanqiao.channels`](../reference/channels.md) or
[`xuanqiao.arc.client`](../reference/arc/client.md). The reference is not committed; run
`mkdocs build` to generate it.

## Building the docs

`docs/` contains the hand-written reference. Docstrings on every public model,
builder and REST method are the source of truth. The `docs` extra installs
`mkdocstrings` so you can add generated pages when needed:

```bash
pip install -e ".[docs]"
mkdocs serve
```
