# Hot reload

XuanQiao can reload Arc extensions while the bot is running. The gateway connection,
cache and voice connections stay alive, so changing a command does not require a
reconnect.

Hot reload applies to modules loaded with
[`Client.load_extension`](../api/index.md) or
[`Client.load_extensions_from`](../api/index.md). Code outside extensions is not
reloaded in-process; `xuanqiao dev` restarts the whole process instead.

## Install

```bash
pip install "xuanqiao[dev]"
```

The extra installs [`watchfiles`](https://github.com/samuelcolvin/watchfiles), the only
additional dependency. `xuanqiao.arc.dev` imports it lazily, so the rest of the framework
works without the extra; `enable_hot_reload` and `xuanqiao dev` raise `RuntimeError` when
it is missing.

## CLI

```bash
xuanqiao dev bot.py --extensions extensions --guild-id 123456789012345678
```

`xuanqiao dev` runs the entry point with `runpy`, enables hot reload on the first
`arc.Client` instance created, and watches the selected directories. Options:

| Option | Default | Description |
| --- | --- | --- |
| `app` | — | Path to the bot entry point, for example `bot.py`. |
| `--extensions DIR` | directory containing `app` | Directory to watch. Repeat the flag to watch several directories. |
| `--guild-id ID` | none | Register every command in this guild after a reload. |
| `--debounce SECONDS` | `0.3` | Delay used to group rapid saves into one reload. |
| `--no-sync` | off | Do not sync commands after a reload. |

The process restarts automatically when a watched `.py` file that does not belong to a
loaded extension changes, for example the entry point or a config module. Only the first
client created by the entry point is managed; create additional clients with
[`enable_hot_reload`](#library-api) if needed.

Run `xuanqiao` or `xuanqiao info` to print package and interpreter information. See
[Command line interface](cli.md) for the full CLI reference.

## Library API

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

[`enable_hot_reload`](../api/index.md) starts the watcher from a startup hook, or
immediately if the client is already started. It returns a `HotReloadHandle`:

```python
handle = arc.dev.enable_hot_reload(client, paths=["extensions"])
handle.stop()          # stop watching
# await handle.wait()  # wait until the watcher task ends
```

| Parameter | Default | Description |
| --- | --- | --- |
| `paths` | `extensions/` under the current directory | Directories to watch. |
| `debounce` | `0.3` | Seconds between the last change and the reload. |
| `guild_id` | `None` | Sync every command to this guild after a reload. |
| `sync_commands` | `True` | Sync commands after each successful reload. |
| `restart_on_unknown` | `False` | Re-exec the process when a changed file is not part of a loaded extension. |
| `restart_argv` | `[sys.executable, *sys.argv]` | Argv used for the restart. |

`enable_hot_reload` raises `RuntimeError` if `watchfiles` is not installed or a watched
path does not exist.

## What is watched

Only `.py` files inside the watched directories that also live under the current working
directory are considered; run the bot from the project root. The module name is derived
from the path relative to the working directory, and `__init__.py` maps to its package.

These directories are ignored: `.git`, `.hg`, `.nox`, `.pytest_cache`, `.venv`,
`__pycache__`, `node_modules`, `site-packages` and `venv`. `.pyc` and `.pyo` files are
ignored as well.

A changed file is matched to its owning extensions:

- the extension's own module and its submodules, such as `extensions.music.*`;
- any project module imported while that extension's loader ran, kept in a per-extension
  module set.

All owners are reloaded. A helper imported by several extensions is therefore reloaded
for each of them.

With `restart_on_unknown=True` (the CLI default) a change that matches no extension
re-execs the process. With the default `False` the change is ignored.

## What is reloaded

While an extension loader runs, XuanQiao records everything it registers:

- plugins, and all commands and listeners owned by them;
- commands added directly with `client.include` or `client.include_slash_group`;
- event subscriptions made with `client.subscribe` / `client.listen`;
- type dependencies set with `client.set_type_dependency`;
- tasks created with `client.create_task`;
- project modules imported by the loader.

On reload the old registrations are removed, the module and its private helper modules are
purged from `sys.modules`, stale bytecode is deleted, and the module is imported and loaded
again. An `@arc.unloader` callback is optional.

`@arc.unloader` is still called when present. Use it for resources that tracking cannot
know about, such as closing database pools or flushing files:

```python
@arc.unloader
def unload(client: arc.GatewayClient) -> None:
    client.remove_plugin(plugin)
    client.get_type_dependency(Database).close()
```

Without tracked state and without an unloader, `unload_extension` raises
`ExtensionUnloadError`. Loading an already loaded extension raises `ExtensionLoadError`.

## Manual reload

You can reload without the watcher:

```python
client.reload_extension("extensions.music")

# Also purge a helper shared with another extension:
client.reload_extension("extensions.music", modules=["shared.database"])
```

`reload_extension` compiles the current source before unloading anything. If the module is
not loaded it is simply loaded. Only modules that belong to the extension are purged, even
when they are passed in `modules`.

## Command syncing

After a reload the watcher syncs commands when `sync_commands` is enabled:

- with `guild_id`, every command is registered in that guild; global commands that are
  already registered are left untouched. Guild commands update instantly.
- without `guild_id`, the normal global sync runs. Command code updates immediately, but
  Discord may keep serving old names, descriptions and options for a while.

Set `sync_commands=False` or pass `--no-sync` when you changed only the command body and do
not want to hit the REST API. In that mode Discord keeps the previous command definition
until the next sync.

To sync manually, for example after a reload done by hand:

```python
await client.resync_commands()
await client.resync_commands(guild=123456789012345678)
```

## Failure handling

Before unloading anything, every source file of the extension is compiled. A syntax error
is logged and the old extension keeps running.

If the new module fails while it is being imported or loaded, the partially registered
state is rolled back, the extension stays unloaded, and the error is logged. Fix the file
and save again to retry; the process keeps running. Reload errors are caught per extension,
so one broken extension does not stop the watcher.

## Limitations

- Reloading replaces plugin objects. State stored in plugin attributes is lost; keep state
  in dependencies, the cache or external storage.
- Module-level resources (connection pools, HTTP sessions) are recreated. Close them in an
  `@arc.unloader`.
- User-defined classes get new identities after a reload, so `isinstance` checks against
  instances created before the reload fail. This matters for custom exception classes in
  error handlers.
- Client-wide settings (error handler, locale providers, client-level hooks) are not rolled
  back. Configure them once in the entry point.
- In-flight command invocations finish on the old code objects. New events use the new
  plugin.
- A helper module imported by several extensions is reloaded for every extension that
  imported it.
- Files outside the current working directory and non-`.py` files are never reloaded.

## Troubleshooting

| Symptom | Cause |
| --- | --- |
| `RuntimeError` mentioning `watchfiles` | Install the extra: `pip install "xuanqiao[dev]"`. |
| `RuntimeError` mentioning a missing path | A `paths` entry or an `--extensions` directory is wrong. |
| Saving does nothing | The file is outside the watched directories, outside the working directory, not a `.py` file, or in an ignored directory. |
| Old code still runs | The new code raised a syntax or import error; check the log, the old version stays active. |
| Discord shows old command names | Syncing is disabled or the global sync has not propagated; use `--guild-id`. |
