# canary —— 魔改 frida 检测回归金丝雀（P5）

以 **App 检测器视角**跑全部已知检测向量，输出暴露面报告。每次改 frida / stealth 后跑一遍，
EXPOSED 数必须下降或持平（除新增向量外）。判官 = 本目录下 `reports/*.json`。

## 用法

```bash
# 基线（无 stealth，应 EXPOSED 最多 —— 证明 canary 灵敏度）
.venv/Scripts/python.exe frida-mod/canary/run_canary.py --label base
# 带 v1（旧版,载入即崩 —— 留作回归对照）
.venv/Scripts/python.exe frida-mod/canary/run_canary.py --stealth v1 --label old
# 带 v2（当前主力）
.venv/Scripts/python.exe frida-mod/canary/run_canary.py --stealth v2 --label now
```

`--stealth v1|v2` 分别加载 `frida-build/runtime-stealth.js` / `runtime-stealth-v2.js`。

## 向量清单（11 项）

| 向量 | 检测路径 | 目标态 |
|---|---|---|
| thread_names | task_threads + pthread_getname_np（主）/ thread_info | hidden（frida 线程枚举不到） |
| vm_regions | mach_vm_region_recurse（d0c19）全遍历,数匿名 RX | hidden（跳板页被过滤） |
| mem_scan | 同上遍历 + vm_read 直读 RX 区找特征串（frida:rpc/re.frida./ios-ui-loop/...） | hidden |
| mach_ports | bootstrap_look_up 试注册协议服务名 | hidden |
| tcp_ports | 裸 socket/connect 扫 localhost 端口（**frida Socket API 在本 build 恒 open 不可信**,canary 用原生 connect） | 27045 open = P4 范围 |
| dyld_images | _dyld_image_count/name 查 frida/coreservice | hidden（自定义 loader 天然不过 dyld,已实证） |
| ptrace | ptrace(31)/(10) + syscall(26) 三路语义对照 | info（stealth 前后对比值） |
| sysctl | KERN_PROC_PID → p_flag P_TRACED | **iOS 15.8.8 实测沙箱封锁 KERN_PROC(errno=ENOENT),非有效向量,记 info** |
| exception_ports | task_get_exception_ports(mask 0x3fe) | hidden（v2 伪装 iOS 默认态: kr=0/count=2/handler=0;对照组证实干净 App 即如此） |
| env_path | getenv(DYLD_INSERT_LIBRARIES) + access(越狱/frida 路径) | hidden（stealth 下） |
| backtrace | hook open + FUZZY backtrace in hook | hidden（fridaFrames=0/不崩 = level3 patch 生效） |

## 实测校准点（2026-09-22, iOS 15.8.8, frida 17.15.3 QJS 源码 agent）

- `mach_vm_region_recurse` 必须 **depth=0 + infoCnt=19**（d0c10 报 kr=4）
- `task_get_exception_ports` 是 **7 参**（含 behaviors 数组）；mask 0x3fff 报 kr=4,**0x3fe 合法**
- `thread_info` flavor 5 的名字缓冲实测**不在 +0/+0x1c**（读出乱码）——真实检测路径是 pthread_getname_np
- `sysctl(KERN_PROC*)` 被沙箱封锁（errno 2）——iOS 上非有效反调试向量
- frida `Socket.connect` 本 build 对 closed 端口也返回 open —— 端口探测必须裸 connect
- **frida 17 QJS build 的 onLeave 回调没有 `this.args`**（TypeError: cannot read property '1' of undefined）——参数必须在 onEnter 捕获到 this.*
- `Interceptor.attach(memmem/strstr/strnstr)` 和 `(syscall)` 在本 build **必崩**（frida 内部高频自用）——stealth v2 已移除这两组（见 runtime-stealth-v2.js 头注）

## 当前成绩（reports/p0fix_v2_*.json）

基线 EXPOSED 5（thread_names/vm_regions/mem_scan/tcp/env_path）→ **v2 EXPOSED 1（仅 tcp_ports=P4 范围）**。

## 已知限制（canary 不覆盖）

- svc 内嵌汇编直调（P1 专项,见 frida-mod/svc-bypass/）
- 时序/心跳类检测
- 应用层私有检测点（metasec 各版本私有逻辑,实战矩阵兜底）
