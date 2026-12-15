# 汽水音乐纯协议 e2e 最终交付报告（21.3.0，2026-10-23 收束）

## 一、交付状态总览

| 模块 | 状态 | 证据 |
|---|---|---|
| 传输层 G0（TLS/JA3、ALPN h2、HTTP2 SETTINGS、头顺序） | ✅ | 68 ClientHello 与 pure_client 一致 |
| 头语义 | ✅ | X-Argus==base64(LE32 Khronos) 125/125；X-Ladon 125/125；x-ss-dp 66/66；x-bd-kmsv 158/158 |
| B2'（TicketGuard/req_sign_ree/公钥策略） | ✅ 服务端流程 200 | /passport/*、device_register、get_client_cert/verify_pub_key |
| B3（新设备注册+账号会话） | ✅ 字段/流程闭环（登录外部） | device_register 字段集、会话复用条件 |
| 前置埋点 | ✅ 模板 | 169 条事件模板（21.1.0 capture） |
| 点赞业务链模板 | ✅（21.1.0 验证；21.3.0 结构一致） | card→collection→media_v2 + 判官定义 |
| **B1 三头生成算法（x-gorgon/x-helios/x-medusa）** | ❌ 未闭环 | 见第二、三节 |

## 二、VM 去虚拟化交付（用户指定方向，已完成）
- 签名控制程序 **0x11097CA30**：5376 words / 0x5400B，与真机捕获 progHex 逐字节一致；
- 全量 VM 汇编 5600 行：`devirt/vm1_2130/signer_prog_2130.disasm.txt` + `signer_prog_2130.json`；
- VM#1 ISA 全解（2×64 opcode 表、state 0x19637、94 handler/147 槽）；unicorn 回放 2071 步→RET；
- host-call 机制实证：`blr x8 @0x10CD7B384`（out[0] 回调装载）；实际 native host 目标 0x10CDA5A74 / 0x10CDB0048 族（CFString/memcpy/append/位域格式化）；
- 关键否定：VM 字节码内无 SHA/AES/MD5/CRC 常量、无字节循环、无 20/32/36B 缓冲 ⇒ **trio 不在 VM 字节码内**；
- 多会话实测：signer trampoline 0x10CDE7C48 在 122 条 blob 会话中 0 调用 ⇒ 多数请求走**纯 native** 路径。

## 三、已排除的 native 层（负面证据汇总）
- VM#0 native 链 0x10CEC2780/3FF0/2D10：完整 CFF 去平坦化后无 crypto/编码/20B 缓冲；
- native 消费方 0x10CEC4618/0x10CDD46A8：字符串/序列化助手；
- 安全头注册表 0x10D3F1514（35 头名，x-gorgon@+0x2E8）+ builder 0x10D3F0EEC + apply 0x10D3F185C：头名+配置字典，非数值计算；
- Argus/BDXSecureKit 10+ 类（ArgusBaseDelegate 等，IMP 全提取）：Lynx/Web 安全校验与埋点；
- 常见 crypto 导出、SHA1 block 0x10CD46618（trio 会话 0 调用）、AES 候选密钥（2276×16B+873×32B，ECB/CBC 全失败）；
- 大写头名（X-Gorgon 等）二进制 ASCII/UTF-16 不存在：捕获的“头块”= **HTTP dump/日志**；线上真实头小写；
- blob 时刻堆内：52 hex gorgon 文本仅存在于 dump；gorgon 20B/helios 36B 原始摘要 0 命中（69MB 手写扫描）。

## 四、工具/环境限制（导致无法观测 native 计算点）
- 对 VM/解释器/中间地址 Interceptor 破坏 adr/PC 相对寻址 → App 崩溃；
- 魔改 Frida agent 无 HWBP/ObjC bridge；debugserver 不可用；
- 热 hook（malloc/string/compare）触发 watchdog；
- 页保护取写 PC：0.6s 内进程被终止；
- 全堆大范围手动扫描（512MB）→ watchdog；
- **Memory.scanSync 静默失效**（已用对照实验证实，改手写分块扫描）。

## 五、结论与后续选项
- 纯算三头算法在当前工具/权限下无法观测与还原；其余 e2e 组件均已就绪（含 21.1.0 验证链路）。
- 继续需用户选择：
  - **A** 继续纯算：需新工具/权限（debugserver/HWBP 级调试、内核级跟踪、或更高权限环境）；
  - **B** 混合交付：设备侧轻量签名 + PC 纯协议主链（可立即 e2e，与“不依赖真机”冲突）；
  - **C** 业务先行：21.1.0 链路 + 设备签名跑点赞判官（需批准发真实请求）。

## 六、产物索引
- 文档：`docs/FINAL_REPORT_2130.md`、`docs/HANDOVER_2130.md`、`docs/FINAL_STATUS_R63–R75.md`、`docs/VM_SIGNER_DEVIRT_2130.md`、`docs/VM0_CFF_DEVIRT_2130.md`、`docs/VM1_*.md`、`docs/SEC_HEADER_TABLE_2130.md`
- 数据：`devirt/vm1_2130/*`（VM 汇编/回放/注册表/consumer）、`dynamic/runs/np167–np249`
- 脚本：`scripts/pure_trio_2130.py`（格式骨架）、`scripts/pure_signer_vm_2130.py`（VM 反汇编/回放）、`scripts/dyn_probe*.js`
- 设备：iPhone X / iOS 16.7.15 / App 21.3.0 已登录；Keychain 未动；未发真实请求；判官未运行。
