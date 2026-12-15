# 非 MSSDK global filter block 定性（task-106）

> 材料：0x109f04da8/0x109f04e18/0x10a69a70c/0x10ac3a65c/0x10ac3a740 全函数反汇编、selref/字符串扫描、注册者类解析。
> 产出：`devirt/sign_core/global_blocks/gb_scan.json`；脚本 `scripts/vm_gb_scan.py`。纯离线。

## 0. 核心结论（全部定性）

| # | 结论 |
|---|---|
| 1 | **5 个非 MSSDK global block 全部定性**，均**不是三头写入 block**：2 个 TTNet 请求/响应 handler、1 个 APM trace-log block、2 个 TTAccount X-Token 账号 filter |
| 2 | **无一调用 B1 invoke 0x10cdb9218、FarmHash 0x10d10f4f8、MSSDK CFF 0x10cc–0x10cf**；无一直接读/写 request C++ `_form` |
| 3 | 唯一写 header 的：**0x10a69a70c**（HMDTTNetMonitor APM block）→ `setValue:forHTTPHeaderField:` 写 **`x-tt-trace-log`**（值 '01'/'02'），非三头 |
| 4 | **重要负结论**：静态可枚举的 global block 中**没有三头写入 block** ⇒ 三头写入 block 是**运行期注册的 stack block**（无法静态枚举 invoke）或 MSSDK CFF 深层路径 → 必须 dynamic 枚举 |
| 5 | 注册者解析：**0x10a69a4a0 = `-[HMDTTNetMonitor startExchangeTTNetRequestFilterBlockSetter]`**（setRequestFilterBlock: 路径，注册 0x10a69a70c）；**0x10ac3a470 = `+[TTAccount(SessionToken) addTTNetFilterIfNeeded]`**（注册 TTAccountXTokenRequestFilter/ResponseFilter） |

## 1. 6 个 block 定性表

| invoke | 大小 | 来源/注册者 | 语义 | 写 header? | B1/Farm/CFF | 三头嫌疑 |
|---|---|---|---|---|---|---|
| **0x109f04da8** | 112B | 0x109f04ce8（main） | `[sharedInstance handleTTNetRequestIfNeeded:]`（TTNet 请求 handler 分发） | 否 | 无 | **NONE** |
| **0x109f04e18** | 140B | 0x109f04ce8（main） | `[sharedInstance handleTTNetResponseIfNeeded:response:]`（响应 handler 分发） | 否 | 无 | **NONE** |
| **0x10a69a70c** | 312B | 0x10a69a4a0 = `-[HMDTTNetMonitor startExchangeTTNetRequestFilterBlockSetter]` | APM/监控：trackerConfig/enableTTNetCDNSample/enableAPIAllUpload → **写 `x-tt-trace-log`**（'01'/'02'） | **是（x-tt-trace-log）** | 无 | **LOW-MED**（非三头） |
| **0x10ac3a65c** | 228B | 0x10ac3a470 = `+[TTAccount(SessionToken) addTTNetFilterIfNeeded]` | 账号 token 请求 filter：`innerAddXTokenToRequest:`/requestXttTokenActionBlock/sharedAccount → 加 **X-TT-Token** | 间接（账号 token） | 无 | **NONE**（三头无关） |
| **0x10ac3a740** | 452B | 同上 | 账号 token 响应 filter（block_invoke，无 sel 常量，账号 token 处理） | 否 | 无 | **NONE** |

- 补充：0x10cdbff90（MSSDK 请求 block）已在 task-103 定性为 x-bdms-payload builder；0x10cdc0b1c 为 MSSDK 响应 block。

## 2. 注册者/注册细节

### 2.1 TTAccount(SessionToken) addTTNetFilterIfNeeded（0x10ac3a470）
- 日志：`Start setup ttnet xtttoken filter`（cfstr）、`TTAccountSDK`、`TTAccount+SessionToken.m`
- 注册流程（反汇编）：
  ```
  [TTNetworkManager shareInstance] setEnableReqFilter: ...
  ... addTokenRequestBlockerIfNeeded
  TTRequestFilterObject* f = [[... alloc] initWithName:@"TTAccountXTokenRequestFilter" requestFilterBlock:block1];
  [manager addRequestFilterObject:f];
  f2 = [[... alloc] initWithName:@"TTAccountXTokenResponseFilter" responseFilterBlock:block2];
  ...
  ```
- 结论：**账号 X-TT-Token filter**（请求/响应），与 x-gorgon/helios/medusa 无关。

### 2.2 HMDTTNetMonitor startExchangeTTNetRequestFilterBlockSetter（0x10a69a4a0）
- 通过 `setRequestFilterBlock:` 注册 block 0x10a69a70c（literal 0x1120ebed8）
- block 内：trackerConfig/baseApiAll/enableAPIAllUpload/enableTTNetCDNSample → `setValue:forHTTPHeaderField:` 写 **x-tt-trace-log**（APM trace 采样子）
- 结论：APM/监控 header，非三头。

### 2.3 main 注册函数 0x109f04ce8
- 注册两个 global block（0x1120be9f8→0x109f04da8、0x1120bea18→0x109f04e18）
- block 分别转发 `handleTTNetRequestIfNeeded:`/`handleTTNetResponseIfNeeded:response:`（业务 hook 分发器）
- 结论：请求/响应业务 hook 分发，不直接写 header。

## 3. 三头候选排序（更新）

| 排序 | 候选 | 依据 |
|---|---|---|
| 1 | **运行期注册的 stack block**（dynamic 枚举） | 静态 global block 全部排除三头；stack block 数量多且含 MSSDK/B1 注册 |
| 2 | MSSDK CFF 深层（0x10cd7c958 / 0x10cdd04d8 等） | 0x10cdbff90 内 CFF 调用链，尚未深挖完 |
| 3 | （低）0x10a69a70c | 写 x-tt-trace-log（APM），非三头 |
| — | 0x109f04da8/0x109f04e18/0x10ac3a65c/0x10ac3a740 | 已排除（handler/账号 token） |

## 4. dynamic 优先级与 hook 清单

| 优先级 | 目标 | 动作/期待 |
|---|---|---|
| P0 | **withoutLock 0x1096b130c 的 3 个 blr**（0x1096b1484/0x1096b15b8/0x1096b178c） | onEnter dump `x0=filter 对象`、`[x0+0x10]=block 指针`、block flags/invoke、`x1=context/request`；**blr 前后 dump request allHTTPHeaderFields + C++ _form map（0x109671e24）diff** → 找新增三头头的 block |
| P0 | **addRequestFilterBlock:/setRequestFilterBlock: IMP**（0x10967f664/0x1096b01a4 等） | onEnter dump x2=block（flags/invoke/descriptor、调用栈）；记录注册者 → 运行期 block 清单 |
| P1 | **MSSDK 注册函数 0x10cdbfd7c 及 0x10cdbfe94/e a8** | 确认仅注册 2 个 global block；如还有别的 MSSDK 注册点（栈 block）从调用栈抓 |
| P1 | **0x10cdbff90 内 CFF 深层**（0x10cd7c958/0x10cdd04d8/0x10cd4511c/0x10cd44de8） | dump 入参/返回；查三头值/长度 26/36/942 或 52hex/48b64 |
| P2 | 0x10a69a70c / 0x10ac3a65c / 0x10ac3a740 | dump 写入 header 的 name/value（验证仅 x-tt-trace-log / X-TT-Token，排除三头） |
| P2 | B1 invoke 0x10cdb9218 | 与 P0 blr 时间对齐；onLeave dump request headers |
| P3 | 全局 block 扫描修正版 | 用注册调用点关联（已 7 个），不做全数据启发式 |

## 5. 未解/边界
- 三头写入 block 是 stack block 的证据：静态 7 个 global block 全部排除；需 dynamic（P0）拿全部运行期 block 与 headers diff。
- 0x10cdbff90 的 CFF 深层仍未定性完（0x10cd7c958 4280B 是重点）。
- 0x109f04ce8 所属类（main 注册者）未解析（IMP 不在 objc 方法表，可能是 C++ 初始化/静态构造）。

## 6. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_gb_scan.py
# 输出 devirt/sign_core/global_blocks/gb_scan.json
#   含 5 个 invoke 的反汇编/调用/sel/字符串/评级、literal 引用者、TTAccount/HMD 注册细节
```
