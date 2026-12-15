# 酷牛 net.kuniu — 逆向子项目

> MAGAPPX 平台社区/直播 App，版本 6.4.1(145)，App Store 公发。iPhone 7 Plus / iOS 15.8.8 / Dopamine rootless。
> 现状：**砸壳完成 + 登录协议完全离线还原 + 单次 e2e 服务器受理验证通过**。

## 目标说明

- Bundle：`net.kuniu`
- 壳：仅 Apple FairPlay **部分加密**（`cryptsize=4096`，cryptoff=0x244000），**无第三方加固/混淆**（4485 个 ObjC 类全解析、字符串全明文）。
- 第三方 SDK 自带保护（不影响主程序静态）：数美 STEE 风控 `stee_isJailbreak_1..7` + sysctl 反调试 + frida-server 路径检测；广点通 GDT 广告 SDK 自身混淆。
- 网络栈：h2 + h1；业务域 `app.kuniunet.com`（PHP 后端）。

## 现状（已完成）

| 环节 | 结论 | 产物 |
|---|---|---|
| 砸壳 | 主二进制 cryptid 1→0，校验通过；4 个 appex 中 NotificationService 未砸（FBS 拒 spawn，无关协议） | `dump/kuniu_decrypted`（跑 `dump_kuniu.py` 现生成，39MB，未随仓保留） |
| 静态 | 无壳无混淆；登录入口 `-[MAGApiRequestHeaderProvider mag_signSecretKey]`（偏移 0x22e878）、RSA 公钥 @0x18477a9 | `analysis/STATIC_ANALYSIS.md` |
| 抓包 | 纯原生 `libboringssl` SSL hook + 延迟补钩，离线解 h2(HPACK)+h1 | `hooks/ssl_capture.js` + `scripts/parse_flows.py` |
| 签名还原 | `mag-ss-key`=RSA-1024(时间戳)①、`password`=RSA-1024①、UA 三元组(UUID+两 MD5 指纹)②、`PHPSESSID`③；全部逐字节验证 | `analysis/LOGIN_PROTOCOL.md` |
| 离线引擎 | 不依赖设备批量伪造独立设备+会话+签名 | `scripts/offline_login.py` |
| 风控守则 | 服务端信号面 + 已留痕 + 加固措施 + 运营红线 | `analysis/RISK_CONTROL.md` |

一句话结论：登录协议**完全离线可伪造**——RSA 公钥加密（公钥在二进制里）+ 两个 MD5 设备指纹（公式已破）+ 服务器下发 PHPSESSID。无硬件 attestation、无每请求挑战、无设备端私钥。

## 入口

```bash
# 1) 砸壳（spawn+resume，纯原生读 base+cryptoff 4096 字节覆写）
.venv\Scripts\python.exe projects\kuniu\dump_kuniu.py

# 2) 抓包（spawn 挂起态先装 hook 再 resume；只连 27045）
.venv\Scripts\python.exe projects\kuniu\scripts\capture.py         # 落 capture/*.jsonl
.venv\Scripts\python.exe projects\kuniu\scripts\parse_flows.py     # 还原请求/响应

# 3) 离线登录（离线，不依赖设备）
.venv\Scripts\python.exe projects\kuniu\scripts\offline_login.py --batch accounts.txt --jitter 5
```

## 桌面客户端 v1.2.3

客户端入口为 `projects/kuniu/entry.py`，界面与本地服务由 `app.py` 提供。EXE 会打开系统浏览器，当前不依赖 pywebview；优先支持最新版 Chrome、Edge、Brave，Firefox/Safari 走各自可用的 HLS/PiP 降级路径。HTTP-FLV 与 RTMP 不是浏览器原生格式，请使用本地 HLS 播放或“转推服务器”，界面不会再把它们误报成可原生播放。

- Document PiP 默认申请尺寸为 1700×956，并提供尺寸预设和自定义宽高；浏览器仍可能按屏幕与自身上限缩小，开启后界面会显示实际值。
- 弹窗内容区不再添加额外内框，画中画始终移动当前的同一个 `video`，不会复制第二路画面；窗口标题栏、边框等系统装饰由操作系统和浏览器绘制，网页无法移除。标准 PiP 以及 Safari 的最终窗口尺寸也由浏览器控制。

```powershell
# 源码启动（不自动打开浏览器）
.\.venv\Scripts\python.exe .\projects\kuniu\app.py --nogui

# 离线回归（不会登录，也不会访问酷牛上游）
.\.venv\Scripts\python.exe -m unittest discover -s .\projects\kuniu\tests -v

# 可复现构建依赖
.\.venv\Scripts\python.exe -m pip install -r .\projects\kuniu\requirements-client.txt

# 推荐目录版；onefile 版由 KuniuLiveOne.spec 构建
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean .\KuniuLive.spec
```

- 运行日志和账号粘性身份保存到 `%LOCALAPPDATA%\KuniuLive\`，不会写进 onefile 临时解压目录。
- 打包只包含运行所需的 HTML、`hls.js`、协议模块、FFmpeg 及对应第三方许可；不会包含 `identities`、session、测试操作手册或参考图。
- 目录版启动更快且不会反复解压 FFmpeg，作为正式分发形态；onefile 仅作为便携备选。
- 有声验收必须使用实际含 AAC 音轨的源；无音轨素材会明确保持无声，播放器不能凭空补出声音。

## 红线（务必先读 `analysis/RISK_CONTROL.md`）

- **一账号一设备一 IP**；粘性身份/会话已落盘（`identities/{account}.json`），绝不同账号共享伪造身份。
- 密码错误**绝不**试到第 5 次（每会话 5 次锁）；连续失败 2 次=停手查风控。
- 手机 App 与服务器别同时用同一账号；测试号少在真机登（数美画像会脏）。
- e2e 纪律：单次/间隔久/先存 code=0 基线；出现 `is_freeze` / msg 带「锁定」/ 1001 频发=立即冷却。

## 目录

- `ipa/`：加密原包 + `kuniu.app/`；砸壳产物 `dump/`（跑 `dump_kuniu.py` 生成，未随仓保留）
- `hooks/`：`ssl_capture.js`（抓包）/ `login_trace.js`（登录现场）
- `scripts/`：`dump_kuniu.py`·`capture.py`·`parse_flows.py`·`offline_login.py`·`relay_service.py`
- `analysis/`：静态/登录协议/风控三份定稿报告 + 符号扫描脚本
- `capture/`：抓包 jsonl；`artifacts/`：flows/m3u8 中间产物；`identities/`：粘性身份
