# 测试

## 单元测试

```bash
python -m pytest tests -q
```

该测试套件覆盖核心模型、序列化、REST payload、事件、Arc 命令，以及语音传输、
媒体、音频和 DAVE 各层。

## 语音测试

```bash
python -m pytest tests/voice -q
```

若原生依赖不可用，部分测试会被跳过：

| 依赖 | 测试 |
|---|---|
| `cryptography` | AES-256-GCM 传输加密 |
| `pynacl` | XChaCha20-Poly1305 传输加密 |
| libopus（`XUANQIAO_OPUS_PATH`） | Opus 编解码与播放器 |
| `davey` | DAVE 后端基础功能 |
| libdave（`LIBDAVE_PATH`） | 官方 DAVE 后端 |

CI 会安装 Python 依赖并运行纯 Python 测试。原生集成任务需要自行提供 libopus/libdave。

## 文档测试

```bash
python -m pytest tests/test_docs.py tests/test_snippets.py -q
```

`tests/test_docs.py` 会验证 `README.md` 与 `docs/` 中的每个相对链接都能解析，指向生成
的 API 参考的链接都指向真实模块，`mkdocs.yml` 只引用存在的页面，且每个页面都列在导航
中。它还会检查每个英文页面都有 `*.ru.md` 和 `*.zh.md` 翻译，并且翻译中的代码块与英文
原文逐字节一致。

`tests/test_snippets.py` 会编译 README 和 `docs/` 中的每个 `python` 代码块，因此出错的
示例会让测试套件失败，而不是让站点构建失败。顶层 `await` 会被接受，做法是把代码片段
包进一个异步函数；对于有意不是有效 Python 的代码块，请在块内添加 `# snippet: skip`。

此外，CI 还会运行 `mkdocs build --strict`，它也会构建并校验生成的 API 参考。

## 热重载测试

`tests/arc/test_watchfiles_e2e.py` 会启动真实的机器人进程、编辑扩展，并检查运行中的
进程是否会重新加载它。除非安装 `dev` 扩展，否则该测试会被跳过：

```bash
python -m pip install -e ".[dev]"
python -m pytest tests/arc -q
```

## Discord 实际集成

完整的语音测试需要真实服务器和两个客户端：

1. 将两个机器人（或一个机器人和一个用户）连接到同一个语音频道。
2. 一个客户端播放已知音调。
3. 另一个客户端通过音频接收器录制 PCM。
4. 断言存在非静音帧，且 `dave_protocol_version == 1`。
5. 验证两个客户端上的隐私代码一致。
6. 让第三个参与者加入/离开，并断言 MLS epoch 正常切换，且在宽限期之外没有音频丢失。

该测试无法在普通的单元测试 CI 中运行，因为它需要 Discord 凭据。请将其作为发布检查
清单中的一项跟踪，并在覆盖矩阵中记录 API 日期和语音网关版本。

## 静态检查

```bash
ruff check xuanqiao tests examples
pyright xuanqiao/voice xuanqiao/impl/voice.py xuanqiao/api/voice.py
```

语音子系统通过了 Pyright `strict` 检查。继承自 Hikari 的核心存在已知的 Pyright 基线
（Hikari 自身的上游流水线声明其尚未 100% 兼容 Pyright）。不要提高该基线；新增和修改
的模块必须保持干净，继承而来的错误应逐步修复。

不要为了通过 CI 而压制错误。如果第三方 stub 有误，请在最窄的代码行上隔离忽略，并附上
说明原因的注释。
