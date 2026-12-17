# 站D 汽水音乐 ❌ 2026-12-17（本机环境缺失，字节三头体系定性）

## 现状核实
- **web 端无播放器**：qishui.douyin.com 只是下载落地页；`/luna/*` 全部 SPA fallback 回 HTML——没有开放 web API
- 真正的接口在 App/PC 客户端里（luna mweb/pc 通道全部要求字节安全头族）

## 依赖的参考资产结论（soda_music 项目，21.3.0，2026-10-23）
| 模块 | 状态 |
|---|---|
| 传输层 G0（TLS/JA3/h2/头序） | ✅ 复刻完成 |
| 头语义（X-Argus==base64(LE32 Khronos) 等） | ✅ 125/125 验证 |
| B2' TicketGuard/设备注册/证书链 | ✅ 服务端 200 |
| B3 新设备注册+会话 | ✅ 闭环 |
| **B1 x-gorgon/x-ladon/x-medusa 三头算法** | ❌ 未闭环 |

- VM 去虚拟化完成（5600 行 VM 汇编、ISA 全解、unicorn 回放 2071 步），但**实证三头不在 VM 字节码内**，是纯 native 计算
- 已排除 native 层 10+ 类与 2276 个 AES 候选密钥；工具限制（无 debugserver/HWBP）导致无法观测计算点

## 本轮判定
- 汽水 = 字节系最强风控档（同抖音）。协议端实弹的必要条件是 B1 三头，而 B1 需要 **真机级调试环境**（iOS 越狱机 + debugserver/HWBP 级工具）
- 本机（Windows，无越狱 iOS / 无 root Android）→ **环境缺失，非技术路径失败**
- 若未来补齐真机环境，按 HANDOVER_2130.md 的 A/B/C 三选项继续（B=混合交付可最快 e2e）

## 判别法沉淀
- 「官网只是下载页 + /luna/* 全回 SPA HTML」= 该产品无 web 协议面，实弹必须走 App 端
- 字节系音乐产品（汽水/抖音音乐）与抖音共用安全头体系——**打通抖音 a_bogus ≠ 打通 x-gorgon 族**，两者是不同代际的风控（a_bogus 是 web 参数签名，gorgon/ladon/medusa 是 native 传输层三头）
