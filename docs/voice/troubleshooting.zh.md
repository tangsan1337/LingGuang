# 语音故障排查

## `DaveUnavailableError` 或关闭代码 4017

Discord 要求使用 DAVE。请安装一个后端：

```bash
pip install "xuanqiao[voice]"          # installs davey
# or
export LIBDAVE_PATH=/path/to/libdave.so
```

XuanQiao 刻意不回退到明文。不要为常规语音频道禁用 DAVE。

## `AudioCodecError: libopus could not be loaded`

安装 libopus：

- Debian/Ubuntu：`apt install libopus0`
- Fedora：`dnf install opus`
- macOS：`brew install opus`
- Windows：将 `opus.dll` 放在程序旁边，或设置
  `XUANQIAO_OPUS_PATH=C:\path\to\opus.dll`

## 没有发送音频

请按顺序检查：

1. `connection.is_alive`
2. `connection.mode` 不为 `None`
3. `connection.dave_protocol_version` 和 `connection.privacy_code`
4. `connection.latency` / `connection.udp_latency`
5. 机器人在该频道中拥有 `SPEAK` 和 `CONNECT` 权限
6. 每个音频帧恰好产出 3840 字节

DAVE 过渡期间帧会被丢弃（不会以未加密方式发送）。这在加入或离开后的几百毫秒内属于
正常现象。

## 没有接收到音频

- 机器人不能处于聋状态（`deaf=False`、`self_deaf=False`）。
- 必须在音频到达之前调用 `add_audio_sink`。
- Discord 只会为说话状态已知的用户发送音频；说话事件将 SSRC 映射到用户 ID。
- 解码需要 libopus。

## 语音网关以 4006 关闭

本次会话中 `Select Protocol` 被发送了不止一次。XuanQiao 只会发送一次；如果你编写了
自定义连接，请确保 resume 不会再次发送它。

## 语音网关以 4014 / 4022 关闭

机器人被断开或通话被终止。这些代码不应触发重连；XuanQiao 将其视为终止状态。

## 心跳超时

语音网关期望每 `heartbeat_interval` 毫秒发送一次带 `seq_ack` 的心跳。在两次未收到确认
后，XuanQiao 会关闭并重连。请检查事件循环中是否有阻塞性工作；将 CPU 密集型任务放到
executor 中运行。

## UDP 发现超时

防火墙或 NAT 可能阻止出站 UDP。IP 发现需要到 Discord 语音服务器的双向 UDP 路径。请
配置防火墙以允许临时 UDP 端口。
