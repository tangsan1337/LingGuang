# 命令行界面

XuanQiao 会安装 `xuanqiao` 命令。同一个入口点也可以通过 `python -m xuanqiao` 使用。

## 包信息

```bash
xuanqiao
xuanqiao info
```

打印已安装的版本、git 提交、位置、作者、Python 实现和平台。`info` 是默认命令的显式写法。

## 开发服务器

```bash
xuanqiao dev bot.py --extensions extensions --guild-id 123456789012345678
```

以热重载方式运行 `bot.py`，用于 Arc 扩展。关于重载的内容及其限制，请见
[热重载](hot-reload.md)。

| 选项 | 默认值 | 说明 |
| --- | --- | --- |
| `app` | — | 机器人入口点的路径。 |
| `--extensions DIR` | 包含 `app` 的目录 | 要监视的目录。可重复使用。 |
| `--guild-id ID` | 无 | 重载后在指定服务器中同步每条命令。 |
| `--debounce SECONDS` | `0.3` | 将快速连续保存合并为一次重载。 |
| `--no-sync` | 关闭 | 重载后不同步命令。 |
| `--no-restart` | 关闭 | 对于扩展之外的更改不重启进程。 |
| `--no-new-extensions` | 关闭 | 不自动加载新的扩展文件。 |
| `--poll` | 关闭 | 轮询文件系统，而不使用操作系统的更改通知。 |

`xuanqiao dev` 会将入口点所在目录添加到 `sys.path`，以 `__main__` 方式运行该文件，并对
创建的第一个 `arc.Client` 实例启用热重载。已加载扩展之外的更改会关闭客户端并重启进程。
在网络驱动器、容器或 WSL 中，文件系统通知不可靠，请使用 `--poll`。
