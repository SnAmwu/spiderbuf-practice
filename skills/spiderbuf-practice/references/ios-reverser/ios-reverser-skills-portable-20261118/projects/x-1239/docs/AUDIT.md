# x-1239 审计与状态 (16面 / 未知项 / 回滚)

按 ios-protocol-signature 注册谱系参考的 16 面登记。证据类型: S=静态 / R=运行期(hook) / N=网络抓包(SSL 明文) / D=官方能力(未运行)。
强度: ✓=限定范围内确认 / ◐=部分 / ✗=负结果 / ?=未知。

## 1. 16面登记 (冷启动场景)

| # | 面 | 状态 | 证据 |
|---|---|---|---|
| 01 | SDK 清单 | ✓ | S: Frameworks 全量 + 风控 SDK 归属 (STATIC §3) |
| 02 | 初始化入口/顺序 | ◐ | N: robots 探活→oauth2/token→guest/activate→Attestation→config→firelog; pre-main 顺序未 hook |
| 03 | 本地已有状态 | ◐ | R: 数据容器清空后每次启动仍走全链 (无本地 guest 复用); 容器最终仅 8KB 快照 |
| 04 | 远程配置 | ◐ | N: help/settings.json (feature_set_token) 200/304 |
| 05 | 采集条件 | ◐ | 越狱+无 ATT 授权状态下全链照常 (风控信号未阻断注册) |
| 06 | 画像采集 | ? | DeviceRisk/Sardine/Castle 静态在、冷启动无外呼; 采集内容/条件未知 |
| 07 | 特征加工 | ? | attestation_object/key_id/双 CBOR 签名为 SE 出证; 客户端侧加工未拆 |
| 08 | 身份/密钥建立 | ◐ | N: App Attest key_id (SE) + guest_token + bearer; keyID 生成/存储点未 hook |
| 09 | 事件产生 | ◐ | N: firebaselogging batchlog 200 |
| 10 | 队列/批次 | ? | 未观测 |
| 11 | 实际传输 | ✓ | N: 系统 libboringssl h2 via CFNetwork; 代理环境 CONNECT 隧道 |
| 12 | 回执语义 | ◐ | N: guest_token 200 / attestation JWT expires_in 3.6e6 |
| 13 | 回执本地落库 | ◐ | R: 容器仅快照 → guest_token/JWT 不落数据容器 (内存/Keychain 待证) |
| 14 | 账号/会话关联 | ◐ | N: JWT 内 accountId(预登录); 无账号场景 |
| 15 | 业务前置消费 | ◐ | N: help/settings 与后续 twimg 内容拉取依赖 guest/bearer |
| 16 | 更新/恢复 | ? | guest_token TTL/刷新未观测 (300s 窗口) |

## 2. 签名/凭据谱系 (字段级)

| 字段 | 来源 | 生成/封装输入 | 生命周期 | 验证 |
|---|---|---|---|---|
| Basic ck:CS | 静态常量 (构建注入, strings 不可见, 网络提取) | — | 随 build | b64 解码一致 ✓ |
| bearer access_token | 服务端下发 (/oauth2/token) | POST 空 body + Basic | 未测 TTL | 透传至 #3/#5 ✓ |
| guest_token | 服务端下发 (/1.1/guest/activate.json) | Bearer + 空 body | 未测 (账号态切换未知) | 响应原文 ✓ |
| oauth_signature | 本地生成 HMAC-SHA1 | base=POST&enc(url)&enc(sorted oauth params), key=CS&, 无 body hash/token | 每请求 (nonce/timestamp) | **离线逐字节对拍 ✓** |
| attestation_object/key_id/双签名 | 设备 Secure Enclave (App Attest) | key_id=SE 密钥; client_data=版本+环境 JSON; challenge=服务端 nonce 流程 | 跨启动 (App Attest key 不跨卸载重装) | 结构解析 ✓, 服务端验证=200 ✓ |
| integrity JWT | 服务端下发 (HS256) | claims 绑 clientIdentifier/deviceModel/os | ≈1h (expires_in) | 解析 ✓ |
| x-client-uuid | 本地生成 (装机级) | ? (非 IDFV) | 跨数据容器清空存活 → Keychain/设备级 | 单机观测 ◐ |
| x-b3-traceid | 本地随机 | 每请求 | 一次性 | 观测 ✓ |

## 3. 回滚与环境恢复 (2026-11-02 执行)
- 设备 Wi-Fi 代理: 已恢复 `preferences.plist.bak-x1239` 原状 (回滚后 phone 代理=.5:7892 原始死点, 与任务前一致)
- 主机侧: ssh -R 隧道 / tidevice relay 2222 / tcp_relay 7893 — 会话结束即终止
- 设备保留: X 已安装+重签 (用户要求安装); /var/jb/tmp/{X_12.39.ipa,resign*.sh,*.log} 留档可清
- 未动: coreservd@27045 / 27042 原版 / 其他 App 状态 / Keychain

## 4. OPEN 缺口 (下一轮按需)
1. OAuth 签名其余接口覆盖 (仅验 1 条; help/settings 为 Bearer guest)
2. guest_token TTL/刷新/账号切换行为 (需登录态或长窗口)
3. DeviceRisk/Sardine/Castle 触发条件与出网 (登录/支付期 CCCrypt hook + 域名过滤)
4. x-client-uuid 生成点与存储 (Keychain class/服务) — 需 SecItem 运行期取证
5. PalmAPISaas SM4 套件用途 (KYC 流程)
6. h3/QUIC 是否在无代理直连环境承载业务 (本轮代理下未观测)
7. spawn 前 pre-main 阶段 (main() 前 ObjC init ctor 注入面)
