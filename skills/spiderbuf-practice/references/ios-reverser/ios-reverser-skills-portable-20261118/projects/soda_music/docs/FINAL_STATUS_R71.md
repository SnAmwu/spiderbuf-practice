# 汽水音乐 21.3.0 — round 71 状态（trio 生成点仍未定位；VM 去虚拟化交付完成）

## 本轮结果
1. **BDXSecureKit/Argus ObjC 类解析完成**（10+ 类、方法/IMP 全提取）：ArgusBaseDelegate/ArgusConfigManager/ArgusStrategyManager/ArgusInitializer/ArgusMonitor/ArgusLynxSecurityHandler/ArgusSecureUtil。
   - 其语义 = **Lynx/WebView 安全校验、Argus 策略/gecko 配置、埋点上报**；字符串上下文 `argus_security.*`、`lynx_sign_verify`、`setSecurityDelegate:`、`x-security-argus`；
   - **不是** x-gorgon/x-helios/x-medusa 三头生成器。
2. **字符串比较追踪（np237）**：hook 0x10CDB3924/3944/3964 三个比较包装，进程在 13s 内被 watchdog 终止（热路径 hook 过重），未获数据。
3. 此前已确认：大写头名（X-Gorgon 等）在二进制中**不存在**（ASCII/UTF-16 皆无），头块文本是 **HTTP 请求 dump/日志**（`%s %s HTTP/1.1\r\n%s\r\n`、`generate headers:%s`）；真实线上头为小写 `x-gorgon`，其注册表 = 0x10D3F1514（35 头名，x-gorgon@+0x2E8）。

## VM 去虚拟化交付（用户要求方向，已完成）
- 签名 VM 程序 0x11097CA30：**5376 words / 0x5400B**，全量 VM 汇编 5600 行（`devirt/vm1_2130/signer_prog_2130.disasm.txt`）；
- VM#1 ISA 全解（94 handler/147 槽、state 0x19637），unicorn 回放 2071 步→RET；
- host-call 机制实证：`blr x8 @0x10CD7B384`（0x10CD7B36C 装载 out[0] 回调）→ 实际 native host 目标 0x10CDA5A74 / 0x10CDB0048 族（CFString/memcpy/append/位域格式化）；
- 关键否定：程序区无 SHA/AES/MD5/CRC 常量、无字节循环、无 20/32/36B 缓冲 ⇒ **trio 不在 VM 字节码内**；
- 多会话实测：signer trampoline 0x10CDE7C48 在 122 条 blob 会话中 0 调用 ⇒ 多数请求的三头生成**不走 VM#1 host-call**（VM 路径为条件性）。

## 仍未解（B1 三头）
- gorgon 20B tail / helios 36B / medusa 938B 的生成算法、key/IV 与编码路径；
- 已排除层：VM#1（全部程序/执行 trace）、VM#0 native 链（CFF devirt）、native 消费方（字符串/序列化助手）、安全头注册表、Argus/BDXSecureKit、常见 crypto 导出、AES 候选密钥。

## 剩余轮次计划（约 9 轮，上限 80）
1. 低风险静态收尾：整理全部证据/脚本/文档（FINAL_REPORT 更新）；
2. 仅当有新可验证假设时再做动态实验（避免 watchdog 热 hook）；
3. 到轮次上限前向用户给出最终结论与 A/B/C 决策（A 继续专项逆向、B 混合交付、C 业务先行需批准）。
