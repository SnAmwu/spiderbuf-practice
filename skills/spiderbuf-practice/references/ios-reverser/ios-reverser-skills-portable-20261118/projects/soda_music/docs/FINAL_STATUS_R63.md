# 汽水音乐 21.3.0 — round 63 最终状态（B1 三头专项）

## 一句话结论
纯协议纯算点赞 e2e 的**唯一剩余缺口 = B1 三头（x-gorgon / x-helios / x-medusa）生成算法**；其余链路（传输层 G0、账号/设备会话 B2'/B3、埋点、点赞业务链模板）均已闭环并在 21.3.0 复核。判官未运行，未发任何真实点赞请求。

## 已完全确定的架构（21.3.0 实测）
1. **B1 invoke 0x10CE9E218** = TTNet 注册的 `TTHttpRequest` 过滤 block（`__DATA_CONST` 0x1123E4FC0，签名 `v16@?0@"TTHttpRequest"8`）；负责 app 层头（TicketGuard/luna/x-Tt-Token 等）与参数，**非 trio 生成点**。
2. **三头生成线程链**（np190/np202 帧链、np205 配对）：
   `TTNet 管线(0x10D46B3C0 …) → 0x10CEC2780（安全头块处理） → 0x10CEC3FF0 → 0x10CEC2D10 → VM wrapper 0x10CDF5288 → VM#1 0x10CD78BA4（签名程序）`；VM 内回调发射 `http_sign_gen_all` 遥测（0x10CD465BC），**4ms 内**生成含三头的头块（blob）。
3. **签名 VM**：VM#1（soda-vm 已完整反虚拟化：2×64 opcode 表、state 0x19637、94 handler/147 槽）。签名程序在 np205/np207/np209 中稳定命中（例：np205 x0=0x110B38A30 + slide 0x1BC000；np207 同程序不同 slide）。输入经 locals 指针进入 heap（np206/np207 已 dump：含 `_value`/`_version`/`auth_reason` 等字符串与 16 位数组/随机 16B 块）。
4. **VM 输出在 frame/寄存器**（非 out/locals/q1）：soda-vm 用真实 heap 输入回放成功（ins=2071 → VM 返回 handler），200 次写全在 VM 帧区；native 段在 VM 返回后改写 q1 缓冲（140B diff）= **三头编码阶段**。
5. **编码/组装在 VM#0 native 链**：wrapper 0x10CDF5288 是薄壳（VM 返回后仅 canary+ret，无 BL）；编码位于 0x10CEC2D10 → 0x10CEC3FF0 → 0x10CEC2780 链（BL 含 0x10CD43B1C XOR 等）；`0x10CD465BC` 实为遥测事件发射器（事件名 `http_sign_gen_all` 等），不是 hash init。

## 已排除清单（21.3.0 实测/静态）
- ObjC headers / TTHttpRequest setValue 路径（626 次实测无 trio）；
- 常见 hash 导出（CC/boringssl SHA1/SHA256/SHA512/MD5）非 trio 来源；`0x10CD46618`（SHA1 block）在 trio 会话中 0 调用；
- 程序#1（0x1109886D0）、B1 程序#2（0x1109B8930）及若干 worker 程序回放输出为 UTF-16 路径/索引表等，**不含 trio 字节**；
- gorgon 20B 尾部对 2500+ 组明文哈希/窗口编码假设零命中；
- trio 的 raw/hex/b64 均不在 VM 输入、post 状态、blob 前 1–10ms frame dump 中（说明由 native 段即时编码，缓冲随后释放）。

## 三头结构（真机 123+ 样本统计）
- **x-gorgon** 26B：`84 04 [2B 变体] [2B 0/标志] [20B 尾]`，hex 52 字符；
- **x-helios** 36B：base64(36B)，形如 32B 摘要 + 4B ts（或 16+20）；
- **x-medusa** 942B：base64(4B LE ts + 938B 加密 payload)；
- 相关头：`x-argus = base64(LE32 x-khronos)`（125/125 验证）、`x-ladon = AAAAAA==`、`x-ss-dp=8478`、`x-bd-kmsv=1`。

## 剩余未解（B1 三头算法）
1. VM#1 输出（frame/寄存器）与 gorgon 20B tail / helios 36B 的**精确关系/编码函数**；
2. gorgon/helios 的摘要算法（SHA1 家族嫌疑，但既有 SHA1 封装 0x10CD4733C 未能在设备上 hook/未被调用验证）；
3. medusa 938B 加密 payload 的 AES key/IV 与明文结构；
4. native 段 helper（0x10CD90FA4 等）为 metadata 分发 thunk，非 crypto；真正编码函数仍在 0x10CEC2D10/3FF0 静态体中。

## 可继续的路径（按成本）
- **A（纯算续）**：静态反汇编 0x10CEC2D10/0x10CEC3FF0（VM#0 native 链）完整数据流 + 用 np206/np207 真实输入在 unicorn 回放 VM#1 取 frame 输出 → 推编码；或补 hook 0x10CEC2D10 的**调用点补丁/桩**（Interceptor 会崩）——需要 1–2 个专项周期。
- **B（混合交付）**：设备侧轻量签名服务（Frida 调用签名 VM）+ PC 纯协议主链；可立即 e2e，但违背“不依赖真机”。
- **C（业务先行）**：先用 21.1.0 已验证链路 + 设备签名跑通判官（需用户批准发真实点赞请求）。

## 关键产物
- 文档：`docs/VM1_DEEP`、`docs/VM1_PROG2_2130.md`、`docs/VM1_WORKER_2130.md`、`docs/VM1_REPLAY_CAPTURED_2130.md`、`docs/VM1_REPLAY_NP199_2130.md`、`docs/VM1_SIGNER_NP205_2130.md`、`docs/VM1_TRIO_ENC_2130.md`、`docs/B1_BLOCK_IDENTITY.md`、本文件；
- 数据：`devirt/vm1_2130/`（程序/回放 JSON）、`dynamic/runs/`（np167–np212 探针数据）；
- 脚本：`scripts/vm1_2130*.py`、`dyn_probe167–212*.js`；
- 设备：iPhone X / 21.3.0 已登录，keychain 未动，未发真实业务请求。
