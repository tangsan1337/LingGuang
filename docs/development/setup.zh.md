# 开发环境配置

## 环境要求

- Python 3.11–3.15
- libopus（可选，用于音频测试）
- libdave 或 davey（可选，用于 DAVE 集成测试）
- ffmpeg（可选，用于 `FFmpegSource`）

## 安装

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -U pip
.venv/Scripts/python -m pip install -e ".[voice,dev]" pytest pytest-asyncio pytest-timeout pytest-cov pyright ruff
```

在 Linux/macOS 上请使用 `.venv/bin/python`。

`dev` 扩展会安装用于热重载的 `watchfiles`。通过 `python -m xuanqiao` 运行 CLI，
详见[命令行界面](cli.md)。

## 文档

```bash
.venv/Scripts/python -m pip install -e ".[docs]"
.venv/Scripts/mkdocs build --strict
.venv/Scripts/mkdocs serve
```

`--strict` 会把失效的内部链接、未知页面和缺失的导航条目都变为错误。
`tests/test_docs.py` 在不构建站点的情况下检查同样的链接。

`docs/reference/` 下的 API 参考由 `tools/docs_hooks.py` 中的 `on_pre_build` 钩子调用
`tools/gen_ref_pages.py` 写入（生成的页面已加入 `.gitignore`，仅在模块变化时重写）；模块
列表来自 `tools/ref_pages.py`，在添加公开模块时会自动更新。`mkdocs-literate-nav` 把生成的 `SUMMARY.md` 转换为导航
区段，`mkdocstrings` 负责渲染文档字符串。`tools/docs_hooks.py` 仅用于屏蔽由继承的文档
字符串产生的交叉引用警告。

站点通过 `mkdocs-static-i18n` 以三种语言构建：英语位于 `/`，俄语位于 `/ru/`，简体中文位于
`/zh/`。翻译就是与英文页面同名、带语言后缀的文件：`rest/index.md` 对应
`rest/index.ru.md` 和 `rest/index.zh.md`。代码块和链接地址不翻译——如果翻译改动了它们，
`tests/test_docs.py` 会失败。API 参考只有英文版，因为它由文档字符串生成，所以本地化导航
中的「API 参考」指向英文站点。

## 检查

```bash
.venv/Scripts/python -m pytest tests
.venv/Scripts/ruff check xuanqiao tests examples
.venv/Scripts/ruff format --check xuanqiao tests examples
.venv/Scripts/pyright
.venv/Scripts/python -m slotscheck xuanqiao  # optional
```

项目以 Pyright `strict` 模式为目标。新增的公开 API 需要完整的类型注解和文档字符串。

## 本地集成机器人

仓库不跟踪集成机器人。如果你在本地保留一个位于 `testbot/` 的机器人，它会被 git
忽略，并可用于端到端地检验框架：Arc 斜杠命令、网关事件、缓存以及语音子系统。它的
token 从 `testbot/.env` 读取。

```bash
cp testbot/.env.example testbot/.env    # then set DISCORD_TOKEN
python -m pip install -r testbot/requirements.txt
python testbot/bot.py
```

## 项目结构

```
xuanqiao/          core
xuanqiao/arc/      command framework
xuanqiao/alluka/   vendored DI
xuanqiao/voice/    voice subsystem
testbot/            local-only integration bot (gitignored)
examples/           runnable examples
tests/              unit tests
tools/              one-off migration scripts
docs/               documentation
```

## 添加 Discord 端点

1. 在官方 Discord API 文档中确认端点与 payload。
2. 在 `xuanqiao/internal/routes.py` 中添加路由。
3. 在 `xuanqiao/api/rest.py` 中添加抽象方法和文档。
4. 在 `xuanqiao/impl/rest.py` 中实现它。
5. 添加或更新模型，以及实体工厂的反序列化器。
6. 为 payload 构建和反序列化添加测试。
7. 更新 `API_COVERAGE.md`，记录源码与测试状态。

## 添加事件

1. 将不可变的事件类添加到对应的 `xuanqiao/events/*.py`。
2. 在 `impl/event_factory.py` 中添加 `deserialize_*`（若它属于工厂的公开 API，还需添加
   抽象接口）。
3. 在 `impl/event_manager.py` 中添加 `on_*` 处理器，并配置正确的缓存组件和 intent 过滤
   条件。
4. 从 `xuanqiao/events/__init__.py`（以及顶层包）导出该类。
5. 添加测试并更新覆盖矩阵。

## 迁移脚本

`tools/bootstrap_rename.py` 记录了从 Hikari/Arc 到 XuanQiao 的机械式重命名。它不属于
运行时的一部分，也无需再次运行。

## 项目维护者

**XuanQiao（玄桥）** 由 **TangSan** 创建并维护。

- **GitHub：** https://github.com/tangsan1337
- **Discord：** tangsan1337
- **Telegram：** [@tangsan1337](https://t.me/tangsan1337)
- **邮箱：** [danya.fominix@yandex.ru](mailto:danya.fominix@yandex.ru)

支持与安全报告请见[联系方式](../contact.md)。
