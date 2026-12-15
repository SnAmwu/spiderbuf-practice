# 新设备档案 + 动态通道重建（2026-10-16）

> 本文件是**当前活动设备**的口径来源。旧设备（iPhone 7 Plus / iOS 15.8.8 / UDID `RETIRED_DEVICE_UDID…`）已不在线，
> 其历史结论仍有效（见 `SIGNATURE_LINEAGE.md`），但工具链配置已按本文切换到新设备。

## 1. 设备身份

| 项 | 值 |
|---|---|
| 机型 | iPhone X（`iPhone10,3`，A11 / T8015，arm64） |
| 系统 | **iOS 16.7.15**（20H380），Darwin 22.6.0 |
| UDID | `CHANGE_ME_REQUIRED` |
| 越狱 | **palera1n**，rootless（`/var/jb`；设备上可见 `in.palera.loader`） |
| SSH | root 免密已恢复（公钥写 `/var/jb/var/root/.ssh/authorized_keys`）；`mobile` 密码 **`alpine`**（本轮用它 + sudo 推公钥；恢复流程同 `ios_setup_auth`） |
| 设备端 frida | 原版 `frida-server` **17.23.3** 在跑（`re.frida.server.plist`，监听 `127.0.0.1:27042`）——**未动**，作回滚锚 |
| 魔改 frida | **本轮部署**：`/var/jb/usr/sbin/coreservd`（17.15.3 源码版 + level2 + P2 协议改名，thin arm64）监听 `127.0.0.1:27045`；agent `/var/jb/usr/lib/frida-2.0/coreservice.dylib`；daemon label `re.coreload.svc2` |
| 设备端编译 | `clang-16` / `ldid` 可用（无 `otool`/`jtool2`/`python3`；`sha256sum` 可用） |
| 代理 | Shadowrocket（在跑）。**旧记录 `IOS_APT_PROXY=PROXY_HOST:PORT` 未验证**，apt 取源前先核当前出口 |

部署命令（幂等，`--revert` 一键清除；**原版 27042 全程不动**）：

```bash
IOS_DEVICE_UDID=CHANGE_ME_REQUIRED \
  .venv/Scripts/python.exe frida-mod/deploy_frida.py --deploy
```

`frida-mod/deploy_frida.py` 本轮加了 `IOS_DEVICE_UDID` fail-closed 支持（原先硬编码旧 UDID 前缀 + `devs[0]` 兜底，属 R-12 反模式）。

## 2. 主机侧配置（已切换，checker 通过）

`.mcp.json`（真源）/ `.zcode/config.json`（脚本同步）/ `.cursor/mcp.json`（脚本同步）/ `.codex/config.toml` / `.kimi-code/mcp.json` 五处 `IOS_DEVICE_UDID` 已全部改为新 UDID；`tools/check-ios-skills-mcp.py` 的规范 UDID 同步更新 → `PASS: 363 checks`。

标准端口 relay（本轮重建，旧设备的两条陈旧 relay 已清理）：

```bash
.venv/Scripts/tidevice.exe -u CHANGE_ME_REQUIRED relay 2222 22
.venv/Scripts/tidevice.exe -u CHANGE_ME_REQUIRED relay 27045 27045
```

`connect.get_modded_device()` 默认 27045 直连可用；`ios-device` MCP 需**重启客户端**才会读到新的 UDID env。

## 3. 目标身份核对（关键：同构）

设备上 App：`/var/containers/Bundle/Application/5A5BB47D-732F-4365-AF22-58A76D7A1512/swiftMetalIO.app`，
bundle `com.zhiliaoapp.musically.224B357WK5`（`ALTBundleIdentifier=com.zhiliaoapp.musically`），版本 43.8.0，Team 前缀 `MJ797D8U6F`，`snssdk1233` scheme 在。

**MusicallyCore 逐块对拍 vs 本地基线 `binary_analysis/MusicallyCore`**（设备 545,593,664B / 基线 545,603,280B）：

| 区块 | 设备 sha256(前16) | 基线 | 结论 |
|---|---|---|---|
| 0–16MB | `166de54ffeeece08` | `a2aedbdebb3a8838` | **仅 5 字节差** |
| 16–400MB | 逐块全同 | 同 | 同构 |
| 400–464MB | `830247f8dd16c17a` | 同 | 逐字节同 |
| 512MB–末 | 不同 | — | 签名段 |

那 5 字节全在 load commands 区（`0x2ee1`、`0x2ef0`、`0x6074`），其中 `0x6074` 就是 `LC_CODE_SIGNATURE.datasize`：
基线 `0x68a000` → 设备 `0x687a70`，**差 9616 = 文件大小差**。即：**代码段与分析基线逐字节一致，唯一差异是重签的签名段大小**。

⇒ 全部文件偏移 / VM 地址 / LTC VM 程序 / 0x2609F678 等锚点**直接适用**，不需要重新定位。

## 4. attach 行为（与旧设备不同，务必先读）

- **后台挂起实例 attach 必失败**：`NotSupportedError: unexpected error while resuming process: (os/kern) failure`。
  17:54 那次失败 attach 后进程死于 `EXC_BREAKPOINT/SIGTRAP`（`byProc: exc handler`），主线程栈停在
  `dyld4::prepare → runAllInitializersForMain → notifyObjCInit` ⇒ 该实例是**启动中途被系统挂起**的
  （etime 16 分钟、CPU 仅 0.41s），恢复执行时在初始化器里触发反调试陷阱。
- **正常路径（本轮实测可用）**：`tidevice launch <bundle>` → 等 20–30s 让它把初始化跑完（`ps` 见 `R/U` 且 CPU 时间在涨）
  → 再 attach。前端就绪后 attach 一次成功，可连续签 6+ 次、可反复 attach/detach。
- 该 App 会**自行崩溃**（与注入无关）：13:49、14:03 两份崩溃报告都是 `nanov2_guard_corruption_detected`（堆损坏）
  ⇒ 设备上 App 本身不稳（用户日常在跑，勿据此判断注入有问题）。
- **重扫描警戒**：`scanheap`（tk_arx_capture.js 里的 hex 串全 rw- 扫描）会把 App 拖出
  `cpu_resource` / `wakeups_resource` 报告（18:00、18:02 各一份）。后续要扫内存请改成
  **Uint8Array 逐块字节搜索 + 区域上限**，不要整机 hex 串。

## 5. 本轮活体取证（新增证据）

采集脚本：`scripts/tk_live_sign.py`（attach-only，env 驱动，记录与 R301 同构）、
`scripts/tk_live_window_run.py`（单签窗口转储）、`hooks/tk_live_window.js`、`scripts/tk_dev_auth_setup.py`（公钥恢复）。

- 7 条活签名（`artifacts/live_sign_20261016_175629.json`、`…175759.json`、`artifacts/live_window_W1_20261016_175954.json`）。
- **新长度族**：raw 466 / 482B（旧族是 210/226/242）→ **pieces 427 / 443**（旧 171/187/203，仍是 16 步长）。
- **律在活机复核 6/6**：`head2=LE(rand#2)[0:2]`、`wvar=LE(rand#2)[2:4]`、`rand3field=0d‖LE32(rand#3)‖01d01718`。
- **L 律外推成立**：`L=16-|X|` 在新值 `L=1 / 13 / 16` 上同样成立（旧训练集只有 9/2/10）。
- **密算核输入直接可见**：ARX 核入口 `+0x260D5C54` 的 `x1` 缓冲 = **query 的 ASCII 原文**
  （`6169643d3132333326636f756e743d3130`=`aid=1233&count=10`）+ `80 00…` 填充；
  其 `x0` state 与前 16B 输出在**同一 query 的 6 连签中完全相同** ⇒ 该核只吃 query，不含会话态。
  输出与 `f14 = 72 06‖SM3(query)[:6]` 口径吻合（SM3(query) 前 16B 实测 `1ae4885f1590ec6c2a72efa98da7aafa`）。
- **head8 结构线索（M1）**：4 条 |X|=0（L=16）样本显示
  `head8 = [b0,b1,c,d] ‖ [b0',b1',c,d]` —— **后两字节 (c,d) 在两半完全相同**；前两字节按族有
  `b0: a8→00`、`b1: 4b→cb / 1b→9b / 9a→1a`（即 `^0x80`）的关系（旧族样本 `0042180300421803`、
  `00470005/00c70005` 同型）。这是"W4 双写"的具体形态，是下一轮做生成式拟合的起点。
- **窗口转储结论**：`x0/x1/sp` ±16–32KB 窗口里**只有 query 拷贝**，没有帧/ pieces/head8
  ⇒ 帧与 pieces **不在密算核缓冲邻近区**，M2/M3 的直取要另找锚点（下一轮用写侧钩子或字节扫描）。

## 7. 活体推进（2026-10-16 晚，R311）

**工具全绿**：MCP `ios_info/apps/frida/ssh` 全部指向新机；`ios_frida` 在 TikTok 上 attach 成功（MusicallyCore base `0x1005c8000`）；标准端口 27045/2222 relay 常驻可用。

### 7.1 本轮新钉死的环（活机逐字节）

1. **keystream 生产者 ①（新增活证）**：ARX 核（`+0x260D5C54`）里输入为 `sign_key ‖ LE32(rand#2) ‖ sign_key`（68B）的**两级 SM3**（call6=首 64B 块、call7=余 4B+填充）产出 32B keystream。逐字节对拍成立：
   `swizzle_words(live_out) == fill_keystream(rand2)`（`1f85765e…` ↔ 活捕 `5e76851f…`）。**注意字节序**：设备状态缓冲按 **LE 字**存，项目 `sm3()` 返回 BE 字——比较前必须逐 4 字节反转，否则会误判"公式不符"（本轮踩过）。
2. **SM3 核心身份 ①（活证）**：`sm3("aid=1233&count=10")` 与 ARX 首调输出互为字反转；`sm3(sign_key‖r2‖sign_key)` 与 keystream 链一致 ⇒ 设备确为**标准 SM3**。
3. **装填逆对**：`fill_piece` / `invert_fill_byte` 严格互逆（300/300 随机对）。
4. **`undo_s1_transform_full` 适用于设备长度族**：活样本 `buf[3:] == pieces[1:]` 成立（441/442、425/426，与重放同型）。

### 7.2 本轮定位到的**真实断点**（M2/M3 收口处）

- token → `parse_argus` → S1 → `undo_s1_transform_full` → buf → `undo_fill(buf, rand2)` → **得到的不是 protobuf**：无 `466012054`/版本串/`1233` 锚点、无 `varint(2×khronos)`、`frame[0]≠0x08`。
- 4 种候选映射（buf 正/逆序 × A/B 交换）**全部无结构** ⇒ 设备签的"帧 + 装填输入"阶段与重放样本**不同**，M2/M3 的缺口被精确收敛为**「帧的形态与装填输入映射」**（keystream、填装字节公式、S1 变换这 3 环已各自独立钉死）。
- 反证（跳过重复劳动用）：**帧不在** ARX `x19`(keystream)±64KB、**不在**签名线程栈 ±512KB、**不在** ARX `x0/x1`(query)±16–32KB（都做了逐页转储）。

### 7.3 机制笔记（本设备实测，避免重复踩）

- **数据观察点在本 agent 不可用**：`Thread.setHardwareWatchpoint(0, addr, 8, 'r')` 确实命中（fill 读到 keystream 时会触发），但异常**不进** JS 的 `Process.setExceptionHandler`，RPC 直接抛 `Error: breakpoint triggered`。**执行类**硬件断点（`setHardwareBreakpoint`）才是本仓验证过的路径。
- **重扫描会把 agent 卡死**：整机 400MB 的 hex 串扫描（`scanheap`/`tk_find`）会让 App 内 agent 僵住——之后 `create_script`/`attach` 全部超时。恢复阶梯：`launchctl kickstart -k system/re.coreload.svc2`（daemon 重启）→ 仍超时则重启 App 进程（数据无损）。**今后扫描务必分块、限量、并保持客户端在线。**
- **不要 attach 系统守护进程**：本轮对 `powerd` 的一次 probe attach 使其崩溃（18:32 一份 `powerd` 报告，系统已自动拉起）。业务 App 无此问题。
- **append 陷阱**：App 必须**已启动完成且在前台**才能 attach；启动中途被系统挂起的实例 attach 会失败并可能触发反调试（见 §4）。

### 7.10 R318 构造判定：逐字节无记忆展开**否定**；HWBP 采样坑记录

- **判定器** `scripts/tk_argus_fill_verdict.py`（可复用）：同 query、不同 rand 的 6 连签，各自逆装填后应得到同一串（共享输入字节）。扫 **1152 组合**（9 种输入长度 × 2 输出方向 × 4 ks 相位 × 2 A/B 序 × 4 索引模式），**最高 0.007（随机水平）** ⇒ `out = fill_piece(输入字节, ks[...])` 这类**逐字节无记忆**构造否定。
- 收窄为三种可能：①循环带**滚动状态**；②输入先经哈希/变换；③`0x12a939d10` 不是装填环。
- **HWBP 采样坑（实测）**：执行断点在 `Process.setExceptionHandler` 里**必须每次命中就 `unsetHardwareBreakpoint`**，否则返回后 CPU 重执行同址指令 → 反复陷阱、拿到的全是**同一拍**状态（本轮 8 次命中寄存器与 sp/fp/x19/x10/x8 的 ±64B 内存**全同**即是此坑，不是状态在内存里的证据）。要跨迭代采样：命中→解除→（下一条指令处）重设，或改用 Stalker callout。

- **R319 追加坑（实测）**：在 `Process.setExceptionHandler` **内部**调 `Stalker.follow`（HWBP 认线程→随即 follow）会导致**主机侧 RPC 永久挂起**（脚本 10 分钟不返回；App 本身未死——退出脚本后 App 仍正常）。⇒ 全线程 arm HWBP + 异常处理器里 follow 的组合**不要再用**。正确形态照旧机经验：**单次 attach + 独立（非异常上下文）follow 指定线程**。

### 7.4 R317 装填输入 = **请求 query 串原文**（活机直捕）⇒ Argus 很可能就是 ①

**同签配对捕获**（`hooks/tk_live_pair.js`：HWBP 抓装填循环 + Interceptor 钩 block invoke；本轮 fills=1、toks=0，block invoke 地址 `BASE+0x2609F678` 本轮未命中，待校准）：

- 命中装填循环头时 `x1 = 0x93cc328c0`、`x2 = 466`；**x1 缓冲全文 = 该请求的 URL query 串原文**（`version_code=43.8.0&…&aid=1233&locale=zh-Hans&os_version=16.7.15…`）。466 = 这条 query 的长度；循环小函数 `0x12a93b33c` 被调 **1779 次 ≈ 443×4** ⇒ **循环沿输出走**，query 只是输入。
- 第二个样本 `x2 = 755` ⇒ x2 随请求变（是 query 长度，不是 token 长度）。

**推论（待下一枪证实）**：装填 = **以 (query, keystream) 为输入的键控展开**（循环在输出侧、每输出字节调 4 次小函数）。若 `pieces = f(query, rand2)` 成立 ⇒ **Argus 是 ①（可纯算）**，与“长令牌必然内嵌设备态”的旧判断相反。

**与旧模型和解**：文档里那个 197B “帧”（protobuf 状、含 `aid=1233`/版本串/device_id/`466012054`）**正是同一批请求参数的另一种序列化**。此前“帧不可由 query 推”的结论建立在“只有一个 URL + 把长度变化误当会话累积”之上。

**下一枪（离线，成本极低）**：用活 oracle 拿“可控 query + 同签 pieces”（query 是我们传的、pieces 从 token 反解），对拍候选展开构造（`out[i]=fill_piece(query[i%len_q], ks…)`、链式关系等）。一旦某构造逐字节成立即闭环（信封 / S1 变换与逆 / keystream 均已独立钉死）。

### 7.5 R316 装填循环**已在活机抓到**（HWBP 全线程法），输入=请求参数串 ⇒ 方向修正

**突破的机制要点（可复用）**：本魔改 agent **不处理 RPC 线程的硬件断点异常**（旧文档 R6 记过："RPC 线程 HWBP / NativeCallback → 不处理异常"）。⇒ 用 oracle 在本进程里签名（走 RPC 线程）时，任何 HWBP/观察点都只会得到 `Error: breakpoint triggered`、异常进不了 JS；**必须 arm 到 App 自己的线程、让 App 自己去签名**。做法：`Process.enumerateThreads()` 全量 arm + `attachThreadObserver` 补新线程，然后**等 App 自己发请求**（本轮实测 35 秒内命中）。

**装填循环的活体证据**（HWBP 命中 `0x12a939d10`，来自 Stalker call 迹：callee `0x12a93b33c` 被调 1779 次 ≈ 443×4）：

| 寄存器 | 值（两个不同签各一例） | 判读 |
|---|---|---|
| x1 | `0x9416e2460` / `0x943941200` | **缓冲指针** |
| x2 | `0x1d2`(=466) / `0x2f3`(=755) | **该缓冲长度**（随签变化 ⇒ (buf,len) 对） |
| x9 | `0x12a93b33c` | 装填小函数（JIT） |
| x5 | `0x12a939cb4` | JIT 返回地址 |

**x1 缓冲内容 = 正在组装的完整请求参数串**（实测含 `version_code=43.8.0&app_name=musical_ly&…&os_version=16.7.15&aid=1233&locale=zh-Hans&…`，即本机真实 common params）。

⇒ **方向修正（重要）**：装填的输入是**请求参数**，不是"会话材料"。此前"443B 材料与请求无关"的结论**只对长度成立**（我那次输入变化实验用的是同一台设备、同一套 common params，所以长度不变）；而参数**内容**随签变化。
⇒ 长度族（171/187/203 ↔ 210/226/242）更可能是**参数串长度**（含 App 动态加的 ts 等），而非"会话累积态"——这解释了文档里"count=10 同现三族"的反例（同 URL 的动态参数不同）。
⇒ 若能证实 `pieces = f(params, rand2)`，**Argus 就是 ①（可纯算）**——下一轮的核心验证：固化 x1 缓冲全文 + 同签 token 对拍。

**注意**：JIT 地址（`0x12a939d10` 等）**每 boot 变**；本轮 App 未重启（pid 16812）故有效。重启用 Stalker call 迹重新定位（`scripts/tk_live_stalker` + `hooks/tk_live_stalker.js`）。


### 7.6 R315 约束与两次寄存器扫描（纯 Frida，不动 App 包）

**用户约束（2026-10-16）**：当前 IPA **不得重签** ⇒ §6/§7.4 里的 **in-app dumper 路线（顶替 dylib + 重签）全部排除**；一切只用 **Frida attach**。

**本轮两次有界扫描（都不改 App、不 spawn）**：

| 抓点 | 扫描寄存器 | 命中帧/pieces |
|---|---|---|
| keystream 刚写出（ARX 第二级退出） | 10 个指针寄存器 ±4KB×2 页 | **全否** |
| 签名核返回点（`+0x2609F940`） | 12 个指针寄存器 ±4KB×2 页 | **全否**（只有一处孤立的 `1233` 片段） |

⇒ **帧与 pieces 既不在 keystream 时刻、也不在核返回时刻的寄存器可达内存里**；结合 §7.5 的"瞬态"结论，说明它们只在一个很短的中间窗口存在。

**模型修正（基于本轮全部负结果）**：设备签上 **装填的输入不是 protobuf**。重放样本里"帧=protobuf"只是那次退化情形的产物；设备侧装填输入是**非结构的（会话材料）**，`invert_fill([2B]+pieces, ks)` 得到乱码正是这一点的直接体现（XOR 掩码/反向/state 关系/映射穷举全否）。所以"帧"这个术语在设备侧应理解为"**装填输入生产者**"，而不是"一个 protobuf 缓冲"。

**下一步（纯 Frida，可开工）**：**Stalker 单次 attach + transform 签名线程**（本仓库在该 App 家族上已验证"单 attach + transform VM 区无死锁、签名正常"，见 `SIGNATURE_LINEAGE` §4 R247），在**一次签名窗口**内记录装填循环的 load/store（地址+值）⇒ 直接拿到装填的**输入/输出/keystream 三个指针**，从而定位输入生产者。这是不改包前提下唯一能把装填窗口"拍下来"的手段。


### 7.7 R313 深度复盘：为什么 TikTok 的 Argus 需要「会话材料」（与懂车帝/Awemels 对照）

**背景问题**：同族目标（懂车帝 iOS / Awemels / 安卓抖音）的 `x-argus` 是**平凡纯算**——`base64(LE32(khronos))`，仅 8 字符（懂车帝 88/88、Awemels 328/328、公式跨 App 可复用）。TikTok 43.8.0 的 X-Argus 却是 **624–664 字符**的 blob。为什么？

**家族规律（`projects/dongchedi/docs/TIKTOK_ANDROID_VS_DONGCHEDI_IOS.md` + `SIGN_REUSE_VS_DY.md`）**：字节系同名头分**短令牌 gate**（请求级、纯时间/纯请求）与**长令牌遥测**（内嵌设备/会话报告，②类）。
- 懂车帝把"短"给了 Argus（8 字符），把"长"放在 Medusa/Helios（589–701B）；
- **TikTok 43.8.0 把"长"给了 Argus**（466–498B）——所以它天然属于遥测类，内嵌每签材料；
- 同文档已明确："同名头在不同端/版本可换算法"（iOS Ladon 就退化成 `base64(BE32(khronos))`，Awemels 甚至是常量 `"AAAAAA=="`）。

**本轮新增的决定性实验（项目从未做过：输入变化）**：用活 oracle 对 **5 个不同 URL**（feed count=10 / count=11 / follower-list / passport 短路径 / 带 params）各签一次：

| 用例 | Argus 字符数 | raw | pieces | L |
|---|---:|---:|---:|---:|
| feed count=10 | 644 | 482 | 443 | 12 |
| feed count=11 | 644 | 482 | 443 | 11 |
| follower/list | 644 | 482 | 443 | 11 |
| passport 短路径 | 644 | 482 | 443 | 11 |
| 带 params | 644 | 482 | 443 | 11 |

⇒ **长度与内容族完全不随 URL/params 变化** ⇒ 那段 443B 键控材料**不是请求的函数**，是会话/设备侧材料。这条**否定**了"帧可能由 query 推导"的假设，也正面支持了项目的「②会话材料」定位。

**现状定性（一句话）**：TikTok 这个头是**长令牌/遥测类**；它的"纯"部分（信封、随机源位次、长度律、keystream、SM3 核、S1 变换与逆）**都已逐字节钉死**，缺的只是那 443B 材料的**生产者**——这是代码级问题（钩生产者），不是搜索问题（1.5GB 全扫已证死）。



### 7.8 R312 追加：装填链全链核对与「瞬态帧」定论

**A. 变换与逆在长缓冲上全部正确（离线复核，864 项）**：`s1_transform_full` 的 epilogue 是对**整段最终 S1** 求和（无分块/滚动），逆逐行镜像成立。往返实测 197/197、**429/429、445/445**、173/189/461/181 全通；随机长度 n∈{4..1024} 各 20/20。⇒ 之前"逆可能对长缓冲失效"的猜测**否定**。

**B. 新事实：机器输入 = `[2B 前缀] + pieces`**（仅首、末各 1 字节不同；429/445/461/173/189/197 全部同型；197 重放的 prefix `fe97` 与 r70 迹的数组初值逐字节一致 ⇒ 该逆吃的是设备真输入）。**帧不直接进 S1 机器。**

**C. 装填输入反解：穷举全否（本轮 + 两个并行离线代理合计 >1000 组合）**：
- 448 组合（buf 正/逆序 × ks 相位 o=0..7 × A/B 交换 × 写出方向）+ 4 条活 token + R301-00/01 + h41 真帧：ASCII 针 **0**、`varint(2×khronos)` **0**；`frame[0]==0x08` 仅 4 组（随机噪声水平）。
- 旧机真帧（h41，370B，含全部针、S1=461）正向链最好 **1/370**；穷举 shift(-100..461)×32 相位×交换最大 **8/370**（随机水平）⇒ **370B 锚消息 ≠ S1 机器的输入**。
- 304 组合：把**活捕到的每个 32B 候选**（7 次 SM3 输出 × 原始/字反转，含 `fill_keystream`、`sm3(sign_key)`）当 keystream 试；XOR 掩码 0..255 扫描；反向 ASCII；`rev(pieces ⊕ invert_fill(buf))`（`pieces=state⊕rev(frame)` 关系）：**全部无命中**。
- 旁证：`swz(活捕 x7[8:40]) == fill_keystream(rand2)` 逐字节相等（第三次独立确认 keystream 公式）。

**D. 「瞬态帧」定论（本设备实测）**：1.5GB rw- 全扫（含单范围 1GB，500 秒）：
- `466012054` 有 6 处命中，但**全在静态模板**（`0x28157f130`/`0x2854133e0`/`0x285491170`/`0x93863728b` 等固定地址，同址同偏移、多次扫描不变）；签后立刻读这 4 址，**没有**本签 `varint(2×khronos)` ⇒ 不是逐签帧。
- **`varint(2×khronos)` 全扫 0 命中**、pieces 全长/头尾 48B 全扫 0 命中（两次独立扫描：144s/500MB 与 500s/1.5GB）。
⇒ **逐签帧是短命瞬态，不在常驻内存中**（与旧机 R67「瞬态缓冲三连 blocker」及 R302「内容搜址 0 命中」一致）。

**E. 推论（非实测）**：帧的可靠获取只剩两条——(1) **钩帧的构造者**（在构造点取缓冲指针/内容），(2) **in-app dumper**（旧机 v79 正是靠进程内高频采样抓到的，79 轮 `tk_fr` 帧是唯一真值来源）。纯内存搜索这条路本轮**已证死**，不要再重复。



### 7.9 下一步（R311 版，已被 §7.5-E 更新）

1. **拿填装环 PC**：重新武装观察点但**不装** JS 异常处理器，让 Frida 的 `breakpoint triggered` 带回命中 PC（或改用 `Process.enumerateRanges('r-x')` 找匿名 JIT 区），定位 JIT 里的装填循环 → 在**执行**断点上取寄存器拿帧指针（执行断点本机已验证可用）。
2. **上现成的 in-app dumper**：`artifacts/tkmod/tkdump_v79.c` 是旧机上真正抓到帧（`tk_fr`，370B 带锚点）的那一版；本机 `clang-16`/`ldid` 齐备，部署管线（顶替 `libswiftMetalIODylib` + 重签）在旧机跑通过。代价是要动 App 包（需备份原件 + 可回滚）。



## 6. 下一步（首轮收窄，见 §7.4 的更新版）

1. **pieces/frame 直取**：改用 Uint8Array 字节扫描（避开 hex 串爆内存）+ 单签触发；或按旧案
   "装填现场 HWBP / 0x171 冷启动抓态"规格做定点捕获。
2. **M1 head8 写侧**：以第 5 节的 (b0,b1,c,d) 结构为起点，用 `tk_live_window.js` 扩成
   "对 head8 目标缓冲下 HWBP"，抓第一笔写入（同签内先读后写，需在 S2 环读点前埋点）。
3. **M4/长度族**：新族（427/443）把长度律的训练集从 3 点扩到 5 点，且 L=1/13/16 是新值；
   下一轮可用"同会话连签 N 条"拿累积曲线（会话累积态的直接观测）。
4. **body 通道（f13）**：oracle 的 `params` 字典可造同记录 body；`SIGN_CALLS` 里"能算原始 body 的条数=0"
   这条缺口现在有解 —— 用 `tk_live_sign.py --params '{...}'` 直接产齐全记录。
