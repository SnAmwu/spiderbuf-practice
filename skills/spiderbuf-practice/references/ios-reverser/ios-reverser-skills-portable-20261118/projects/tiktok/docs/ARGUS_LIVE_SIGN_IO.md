# 一次签名输入输出 — 2026-10-15

本轮只准备抓一次 `addSecurityFactorBlock` 的输入输出。脚本是 `hooks/tk_oracle_block.js`。没有装 CFNetwork、memcpy、热路径或 CFF 钩子。没有 `signTwice`。没有 uiopen，没有 spawn，没有清 Keychain，没有重装，没有改网络。`sign_argus`、README、`docs/ARGUS_FRAME_FROM_QUERY.md` 都没改。

## 进程

`com.zhiliaoapp.musically` 在跑，名字 TikTok，PID **87050**。路径是 `swiftMetalIO.app/TikTok`。父进程是 launchd。attach 前状态 `Ss`，已运行约 1 小时 44 分，CPU 时间停在 `0:00.35`，RSS 约 66704 KB，`ps -M` 只有 1 个线程。

没有 attach 已经失败过的 PID 76559。

主机上原来没有 27045 监听。设备上已有 `coreservd -l 127.0.0.1:27045`（PID 350）。本轮只新开了一条到该端口的 relay：`tidevice -u RETIRED_DEVICE_UDID relay 27045 27045`。usbmux 上的设备是这台 iPhone 7 Plus / iOS 15.8.8。

Frida 枚举到唯一运行实例：PID 87050，bundle `com.zhiliaoapp.musically`。对它 attach 了一次，立刻失败：

`NotSupportedError: unexpected error while resuming process: (os/kern) failure`

没有对 87050 再试第二次。失败后进程仍在，状态仍是 `Ss`，CPU 时间仍是 `0:00.35`，仍是 1 个线程。oracle 没有加载，`sign` 没有调用。

## 没有落盘的材料

下面这些都没有拿到，JSON 里对应字段是 null，不是测出来的值：

- query
- body
- khronos
- rand#2
- rand#3
- pieces
- seeds
- head8
- tail

因此没有调用 `sign_argus`，也没有逐字节重装。`artifacts/live_sign_io_once.json` 只记录这次 attach 失败。

## 纯算

整条 X-Argus 仍未纯算。query、body、khronos、显式 rand#2、rand#3 没有独立产生 pieces，也没有产生一条 token。没有 3 条未见真 token 的逐字节对拍。

需要在手机上点一次 TikTok 图标，让进程真正起来。不要由这边 uiopen 或 spawn。若图标只闪一下、界面不出来，到多任务界面划掉这一张卡片，等一会儿再点一次。划掉卡片不会清 Keychain。划掉之后会是新 PID；87050 不能再 attach。

## 再核进程（仍未 attach）

本会话的动态工具里没有 `ios-device` 命名空间，`CallDynamicTool` 返回 `MCP server does not exist: ios-device`。进程查询改走同一 `mcp/ios-device-mcp/server.py` 的 `ios_apps` 与 `ios_ssh`。主机用项目 `.venv`。已有 relay 命令行是 `tidevice -u RETIRED_DEVICE_UDID relay 27045 27045`，本轮复用，没有新开，没有 `get_usb_device()`，没有 27042，没有 `--set-default`。

`ios_apps("com.zhiliaoapp.musically")` 只有一条：PID **87050**，名字 TikTok。76559 已不在。`ps` 仍是状态 `Ss`，CPU 时间 `0:00.35`，已运行约 2 小时，RSS 约 66864 KB。`ps -M -p 87050` 只有这一行进程，没有额外线程行。这仍是上次那只挂死的后台壳。

没有对 87050 attach。公开工具里能把 App 拉起来的是 `ios_frida(spawn=True)` 和经 `ios_ssh` 调 `uiopen`。前者是冷启动，后者会触发启动看门狗。没有别的前台工具，所以停。

没有拿到 query、body、khronos、rand#2、rand#3、pieces、seeds、head8、tail。没有调用 `sign_argus`，没有逐字节重装，没有写 `artifacts/live_sign_io_mcp.json`。

query 仍不能独立造出 pieces。整条 X-Argus 仍未纯算。

## 2026-10-16 00:13 +08 再核（未 attach）

本会话动态工具命名空间只有 `cursor`、`plugin-x-x`（needsAuth）、`user-ida-pro-mcp`（ready）。没有 `ios-device`。按 `ios` 搜索工具结果为空。没有调用 `ios_frida`。

主机 27045 已在监听，owner PID 56272，命令行是项目 `.venv` 的 `tidevice -u RETIRED_DEVICE_UDID relay 27045 27045`。`tidevice list` 只有这一台 iPhone 7 Plus / iOS 15.8.8，完整 UDID 命中。本轮复用这条 relay，没有新开，没有跑 `connect.py` CLI，没有 `get_usb_device()`，没有 27042，没有 `--set-default`，没有新开 SSH 本地转发，没有 kickstart。Frida 是项目 `.venv` 17.15.3。`get_modded_device()` 得到 `socket@127.0.0.1:27045`，枚举没有空、握手没有 hang。

`enumerate_applications` 和 `enumerate_processes` 都只有 TikTok PID **87050**，bundle `com.zhiliaoapp.musically`。76559 不在。只读 `ps`：父进程 1，状态 `Ss`，已运行 `03:32:03`，CPU time `0:00.35`，RSS 43936 KB。路径就是 `/var/containers/Bundle/Application/BAEA08FC-FF08-487F-9B09-BD67F3842C01/swiftMetalIO.app/TikTok`，`ls` 显示该文件在。`ps -M -p 87050` 只有 1 行数据，PRI 是 `4T`，没有展开的线程行。Darwin `ps -M` 里这个 `T` 后缀通常是线程计数，所以按 `4T` 读是 4 个线程，但不能把缺失的明细写成已经核对过的 1。这不改变停止条件：唯一业务 PID 是之前 resume 失败过的 87050，状态仍是 `Ss`，CPU time 仍是 `0:00.35`。

没有 attach。没有加载 `hooks/tk_oracle_block.js`。query、body、khronos、rand#2、rand#3、X-Argus、X-Gorgon、X-Ladon、X-Khronos 都没有字节。没有 pieces、seeds、head8，也没有逐字节对拍。

停止原因：设备侧本轮没有可 attach 的新进程。纯算目标未达成。原始记录在 `artifacts/live_sign_io_mcp.json`。进程状态走 usbmux 上的只读 SSH，没有改 `known_hosts`。

## 2026-10-16 04:11 +08 再核（未 attach）

本会话动态工具命名空间是 `cursor`、`plugin-x-x`（needsAuth）、`user-ida-pro-mcp`（ready）。没有 `ios-device`。按 `ios-device` 搜索工具结果为空。没有调用 `ios_frida`。

主机 27045 已在监听，owner PID 56272，命令行是项目 `.venv` 的 `tidevice -u RETIRED_DEVICE_UDID relay 27045 27045`。usbmux 只有这一台设备，完整 UDID 命中，连接类型 `usb`。本轮复用这条 relay，没有新开，没有跑 `connect.py` CLI，没有 `get_usb_device()`，没有 27042，没有 `--set-default`，没有新开 SSH 本地转发，没有 kickstart，没有 spawn，没有 uiopen。Frida 是项目 `.venv` 17.15.3。`get_modded_device()` 得到 `socket@127.0.0.1:27045`，枚举没有空、握手没有 hang。

`enumerate_applications` 和 `enumerate_processes` 都只有 TikTok PID **87050**，bundle `com.zhiliaoapp.musically`。76559 不在，也没有别的 musically PID。只读 `ps`：父进程 1，状态 `Ss`，已运行 `07:30:00`，CPU time `0:00.35`，RSS 11088 KB。路径仍是 `/var/containers/Bundle/Application/BAEA08FC-FF08-487F-9B09-BD67F3842C01/swiftMetalIO.app/TikTok`。`ps -M -p 87050` 只有 1 行数据，PRI 原文是 `4T`，STAT 列是 `S`，没有展开的线程行。没有按行数点出的线程数，本轮不把 `4T` 换算成已核对线程数。

没有 attach。没有加载 hook。query、body、khronos、rand#2、rand#3、X-Argus、X-Gorgon、X-Ladon、X-Khronos 都没有字节。没有 pieces、seeds、head8，也没有逐字节对拍。

结论：本轮没有可 attach 的新进程。离线齐全样本仍只有 `9a718dee` 一条，3 条 holdout 仍缺样本。原始记录在 `artifacts/live_sign_io_mcp.json`。进程状态走 usbmux 上的只读 SSH，没有改 `known_hosts`。
