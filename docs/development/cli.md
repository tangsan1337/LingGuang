# Command line interface

XuanQiao installs a `xuanqiao` command. The same entry point is available as
`python -m xuanqiao`.

## Package information

```bash
xuanqiao
xuanqiao info
```

Prints the installed version, git commit, location, author, Python implementation and
platform. `info` is the explicit form of the default command.

## Development server

```bash
xuanqiao dev bot.py --extensions extensions --guild-id 123456789012345678
```

Runs `bot.py` with hot reload for Arc extensions. See [Hot reload](hot-reload.md) for what
is reloaded and its limitations.

| Option | Default | Description |
| --- | --- | --- |
| `app` | — | Path to the bot entry point. |
| `--extensions DIR` | directory containing `app` | Directory to watch. Repeatable. |
| `--guild-id ID` | none | Sync every command to this guild after a reload. |
| `--debounce SECONDS` | `0.3` | Group rapid saves into one reload. |
| `--no-sync` | off | Do not sync commands after a reload. |
| `--no-restart` | off | Do not restart the process for changes outside extensions. |
| `--no-new-extensions` | off | Do not load new extension files automatically. |
| `--poll` | off | Poll the filesystem instead of using OS change notifications. |

`xuanqiao dev` adds the entry point's directory to `sys.path`, runs the file as
`__main__`, and enables hot reload on the first `arc.Client` instance created. Changes
outside loaded extensions close the client and restart the process. Use `--poll` on
network drives, in containers or in WSL, where filesystem notifications are unreliable.
