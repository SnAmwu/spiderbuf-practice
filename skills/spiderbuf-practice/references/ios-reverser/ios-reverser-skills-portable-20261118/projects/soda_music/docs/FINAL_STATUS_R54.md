# 21.3.0 最终状态补充（round 54，2026-10-22 21:48）

## 新增结论（rounds 43–54）

### 架构修正
1. **B1 invoke 0x10CE9E218 = TTNet 注册的 `TTHttpRequest` 过滤 block**（`__DATA_CONST` 0x1123E4FC0 block 描述符，签名 `v16@?0@"TTHttpRequest"8`）；每请求调用，负责 app 层头（TicketGuard/luna/x-Tt-Token 等）与参数处理；**不是 trio 生成点**。
2. B1 内部执行：VM#1 runner **0x10CE6120C**（程序#2 0x1109B8930，12KB VM 代码，3072 words）→ 输出 std::string（x26）；native helper 表 0x1123E3680 = ObjC/Swift isa 派发 + 串拼接；程序#2 为循环展开缓冲区处理（soda-vm task-124 已解码）。
3. **三头生成在后台 worker 线程**（np172：tid 259 / 0x10CD780A8 入口），调用 VM#1 0x10CD78BA4 + 0xCECF 框架调度 + 串工具链；SSL 写线程（网络线程）只做头序列化与发送（np167：trio 全在 tid 44035；该线程环内 MSSDK 区调用 = 0）。
4. 传输层 / TLS / HTTP2 / 头顺序已在 21.3.0 复核通过（G0），B2'/B3 服务端流程 200。

### 动态取证能力与边界
- 可用：Interceptor 单点 hook（普通 prologue 函数）、Stalker call 事件（受控窗口）、SSL_write 明文 oracle、CFString/CFDictionary 解码（`Process.getModuleByName('CoreFoundation').findExportByName`）、Memory.protect/patch（__DATA_CONST 可写）。
- 不可用/崩溃：hook VM runner / VM#1 / 闭包片段地址（adr-PC 重定位破坏）；malloc/free 热 hook（watchdog）；B1 block invoke 替换为 ret（App 1.2s 内崩溃，B1 必需）；批量 hook 0xCE59xx/0xCECFxx（崩溃）。
- 线程：B1 线程、签名 worker 线程、SSL 写线程（可能多个）分离；trio 线程稳定为单一 tid（每次进程重启不同）。

### 已定位、待捕获
- 遥测 `http_sign_gen_all` 调用链（round 32）：0x10CD7B388（签名生成核心候选）、0x10CDF52F8（紧邻 X-Neptune 0x10CDF5328）、0x10CEC2D10/3FF0/2780（MetaSec 中间层）→ TTNet 管线。
- **尚未执行**：单点轻量 hook 0x10CD7B388 / 0x10CDF52F8，dump 入参/返回并对拍 trio —— 这是当前最短路径（np100 因多 hook 被 watchdog 终止，未做单点）。
- worker 函数 0x10CD780A8（np174）：x0 = 含 `slide_status` 等字段的请求参数对象；返回指向堆对象（0x283202f40，含指针表）；x8 = continuation/代码地址（非 out 结构）。

## 下一步（round 55+）
1. 单点 hook **0x10CD7B388**：dump x0–x5 + 返回（0x100 hex/ascii），与 SSL trio 对拍；若输出为 26/36B 或 hex 串 → 定位生成器。
2. 同样单点 **0x10CDF52F8**、**0x10CEC2D10**。
3. 若 0x10CD7B388 为生成器：hook 其内部调用的 MSSDK 函数（VM/哈希）逐层下降，或 dump 参数后用 unicorn 复现。
4. 仍不收敛 → 用户决策（A 继续纯算深挖 / B 混合 / C 稳态动态窗口）。

## 判官与红线
- 未发任何真实点赞请求；未运行最终判官；客户端纯算包仍未含三头生成。
- 设备在线、App 21.3.0 已登录、keychain 未动；respring 一次（已恢复）。
