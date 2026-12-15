# 同盾 profile 传输通道（LOCKED 2026-08-06）—— 为什么离线 mint 必被坏标

> 回答「本地离线生成同盾 → 注册/下单失败，真机可过」的物理根因。
> 结论：**同盾 iOS SDK 不走系统 TLS 栈，走「静态 OpenSSL 1.0.2 + 私有前置协议头 + HTTP/2」自持通道**；服务端据此区分真实 SDK 会话与外部重放。离线 urllib（系统 OpenSSL + HTTP/1.1 + 无私有头）从传输层就被识别为非 SDK。

---

## 0. 一句话

```
真机同盾 profile = [私有前置头 TLV] + [OpenSSL 1.0.2 ClientHello] + [TLS1.2] + [h2 POST SM4 body]
离线/NSURL     = [系统 TLS(JA3 不同)] + [HTTP/1.1] + [无前置头]
→ 服务端 mint 通道标签 = 前置头 + TLS 指纹 + h2；离线通道一票否决
```

## 1. 实证链（2026-08-06 全部重新抓证）

| # | 实验 | 结果 | 推论 |
|---|------|------|------|
| 1 | 冷启动 30s 全量 SSL_write/SSL_read hook | 业务 API 明文全见（api-sams/aloha/umeng…）；**同盾域 0 字节** | 同盾不走系统 libboringssl |
| 2 | 主动调 `SCTDReporterTool blackBox` + 每秒轮询 | bb 在 ~2.4s 内由短box→新tokenId（ms=服务端时间，钟差63s） | **mint 真实联网发生**（非 Keychain 恢复） |
| 3 | 全模块扫 SSL_write/SSL_do_handshake export | 仅系统 libboringssl 1 个 | 同盾 TLS 为**静态链副本**（符号被 strip/不同名） |
| 4 | hook nw_connection_start（Network.framework） | `tongdun-fingerprint.walmartmobile.cn:443` 连接被创建 | 走 nw 层，端口 443 |
| 5 | hook connect/connectx/sendto/sendmsg/write/writev 全部变体 | 同盾连接**不可见** | 数据不经系统 socket API export（nw 内部直发） |
| 6 | **全量 write 记录（不依赖 fd 关联）** | **fd=30** 出现：`0b0001 V1.1` 私有头 + `160301` TLS ClientHello + `170303` AppData 2733B | **找到通道**：私有前置头 + TLS + h2 |
| 7 | 金样 hex 解析 | 见 §2 | 通道协议全貌 |

## 2. 通道协议全貌（fd=30 金样，`artifacts/td_channel_tls_h2_gold.json`）

### 2.1 私有前置头（1742B，TLS 握手前发送，TLV 结构）

```
0b0001 00000004 "V1.1"                          type 0x0001: 协议版本
0b0002 00000018 "674457097e5e6a4eeb173e7"        type 0x0002: 24hex=12B 设备/会话标识
0b0003 00000040 "4a6592f2f3935a7c0d494bcc..."     type 0x0003: 64hex=32B 指纹/密钥材料
080004 00000189 ...                              type 0x0004: len 0x189=393B（内容待解）
080005 6a744195                                  type 0x0005: 4B = ClientHello random 前4字节（与TLS绑定）
080006 000009a2                                  type 0x0006: len 0x9a2=2466B（后续 TLS AppData 长度?）
0b0007 000005cb 789c8d566993a3ba15...            type 0x0007: len 0x5cb=1483B，值以 78 9c 开头 = zlib 流
```

- `0x0005` 值与 ClientHello random 前 4B 一致 → **前置头与 TLS 握手强绑定**（防重放/防摘除）
- `0x0007` 是 zlib 压缩流（1483B），内容 = 待解（可能是压缩的设备凭证）
- 结构特征：前缀 3B 可变（0b/08）→ 需全量 1742B 才能定死字段边界

### 2.2 TLS ClientHello（196B，OpenSSL 1.0.2 风格）

```
16 03 01 00 bf 01 00 00 bb 03 03     TLS1.2 record+handshake
random: 6a744195296c4306...
cipher(22): 00ff c02c c02b c024 c023 c00a c009 c008 c030 c02f c028 c027 c014 c013 c012 009d 009c 003d 003c 0035 002f 000a
SNI: tongdun-fingerprint.walmartmobile.cn
```

- **无 TLS1.3（1301/1302/1303）**；cipher 列表 = OpenSSL 1.0.2 默认集 + SCSV → **静态链 OpenSSL 1.0.2**
- 对照 fd=40（TPNS access1.tpns.tencent.com）cipher 列表**相同** → 多个厂商 SDK 都带静态 OpenSSL 1.0.2（JA3 同源），服务端区分靠 SNI + 前置头

### 2.3 之后

```
TLS 1.2 握手（ServerHello/CCS…）→ TLS AppData 469B（h2 HEADERS 首帧?）→ 2733B（SM4 profile body）
```

## 3. 为什么这解释了全部 F1–F4 与离线失败

| 现象 | 解释 |
|------|------|
| F1 未改 live plain 离线重 POST → ORDER_ABNORMAL | python urllib = Windows OpenSSL JA3 + HTTP/1.1 + **无私有前置头** → 非 SDK 通道 |
| F2 新鲜 dump plain 离线 token → ORDER_ABNORMAL | 同上 |
| F3 设备 NSURL 重 POST 同 body → ORDER_ABNORMAL | NSURL = 系统 boringssl（有 TLS1.3 的 JA3）+ 无前置头 → 仍非 SDK 通道（**IP/TLS 出口无关，通道指纹有关**） |
| F4 encrypt-hook 会话 SDK bb → ORDER_ABNORMAL | hook 改变 SDK 内部状态；前置头 `0x0005`（ClientHello random 绑定）与设备会话材料一致性被破坏；或服务端对「collect 与通道凭证不匹配」打标 |
| 真机 FM 会话 mint → commit Success | 完整私有前置头 + OpenSSL 1.0.2 JA3 + h2 = 服务端认可的 SDK 通道 |

**服务端 000 判定的是「报文/加密被接受」；打标判定的是「通道是谁」**。两者正交——离线永远 000 但永远坏标。

## 4. 批量破局路径（按依赖排序）

1. **抓全量私有前置头 1742B**（当前仅 256B 样本）→ 还原 TLV 字段边界与内容
2. **解 type 0x0007 zlib 流**（1483B）→ 判断是否含设备凭证/会话材料；若含密钥 → 需逆向生成式；若只是压缩的设备信息 → 可复现
3. **复现通道**：Python 裸 socket 发送 [私有头] + [OpenSSL 1.0.2 等价 TLS（如用 pyOpenSSL 老版本或移植 ClientHello）+ h2] → 与服务端完成握手 → 再 POST profile
4. **低频 commit 验证**（一票否决制；先存 code=0 基线；失败即停）
5. 若私有头含设备会话密钥 → 通道凭证需设备 oracle 或逆向 SDK 密钥生成（`td_plain_encoder` / packer 层继续）

## 5. 产物

- `artifacts/td_channel_tls_h2_gold.json` — ClientHello + 前置头 256B 样本
- `artifacts/td_probe_mint_timing_*.json` — bb 轮询 + SSL host 全表 + 握手 SNI 全表
- `artifacts/td_domain_all_requests_*.json` — 冷启动全量 SSL 明文（业务域）
- `artifacts/td_socket_channel_probe_*.json` — socket 层探测
- 本次所有探测脚本：`scripts/_capture_td_domain_all_requests.py`、`_td_probe_mint_timing.py`、`_td_capture_channel_probe.py`、`_td_socket_channel_probe.py`

## 6. 对已有结论的修正

- 之前「mint 通道/会话风险标签」是黑盒表述 → **现在是物理机制**：私有前置头 + OpenSSL 1.0.2 JA3 + h2
- 之前「IP/TLS 出口不是判别因子」（F3）→ **修正**：IP 不是；**TLS 指纹/通道是**（F3 用系统 TLS 所以仍坏）
- 离线复现 profile 的 SM4/ETag/seqId 层**不受影响**（服务端接受），缺的是**传输通道层**

---

## 2026-08-06 续:通道已复现(mint 修复)

### TLS 1.2 客户端自实现(精确指纹)
- `scripts/_tls102_client.py`:ClientHello 与真机 fd=30 **逐字节一致**(cipher 列表 + 扩展顺序 SNI/0x000a/0x000b/0x000d/0x0005/0x0012/0x0017,无 renegotiation_info/session_ticket/x25519)
- random 可控 → **preface 0x0005(rand4 == ClientHello random[0:4])绑定可满足**
- 支持静态 RSA(009c,服务端对同盾域的选择)+ ECDHE(c02f)+ AES-GCM record;EMS(RFC7627)已实现
- 关键 bug 修复:record 版本(ServerHello 后必须 0303)、key_block GCM 布局(mac=0)、seq 不重置、handshake_msgs 含 ClientHello

### preface 通道
- preface 走 **UDP 单向注册**(服务端不回),TCP 上纯 TLS(发 preface 到 TCP → EOF)
- rand4 绑定可解(自定义 TLS random)
- **kid/session/start_time 全部可伪造**(C3/C4/C5/C6 全 200)
- 新造 preface 曾 EOF → gold 原样 200 → 差异定位为内容字段;字段矩阵后确认 kid/session/start_time 可改

### 通道 mint v2(正式化)
- `scripts/_td_channel_mint_v2.py`:DeviceIdentity → QIMEI → forge plain(id_only)→ UDP preface + 自定义 TLS POST profile → tokenId → tongDunReportData
- 2026-08-06 16:35 实网 **3/3 新设备参数生成**(QIMEI+通道 mint)
- 产物:`artifacts/td_channel_params_20260806_163529.json`

### 待验证
- 用户在其他设备测试这 3 组参数(通道 mint 的 token 是否被信任)→ 决定批量可行性
- 若绿:#h 字段全量新设备化迭代(umid/#dd/#itr 等)+ batch 集成
- 若红:继续定位(可能 #ak/zid 需设备真实值)

---

## 2026-08-06 决定性验证:离线通道 token 过同盾闸(commit 铁证)

### A/B 对照(buy-now 流程,真机身份 device-id 9dc03...)
- 金标准 getUserCart selectedNumber=0 → 用户那单是**立即购买**(非购物车结算),settle 直接带 spu
- 离线通道 mint token(`6IPV1786018165985QYfpb9u11`,真机 #h 画像 + 新 kid/session,自定义 TLS + preface POST mint)
- 完整 v3 链:settle Success → check Success → **commit OUT_OF_STOCK**
- 对照历史:离线 urllib token 必 ORDER_ABNORMAL_POPUP(F1-F5)

### 判别(LOCKED)
| commit code | 含义 |
|---|---|
| ORDER_ABNORMAL_POPUP | 同盾风控拒绝(token 被打标) |
| **OUT_OF_STOCK** | **token 过了同盾闸**,仅商品库存问题 |
| Success | 完全通过 |

→ **离线通道 mint 的 token 被服务端信任**(闸门从风控变为库存)。通道修复成功。
→ 换有货 spu 即可真下单成功(离线 token 等价于 SDK 会话 token)。

### v3 接口路径(此前用 v1 是大错)
- getSettleInfo: `/api/v3/sams/trade/settlement/getSettleInfo`
- checkGoodsInfo: `/api/v3/sams/trade/settlement/checkGoodsInfo`
- commitPay: `/api/v3/sams/trade/settlement/commitPay`
- getCapacity: `/api/v1/sams/delivery/portal/getCapacityDataList`(仍 v1)
- getUserCart: `/api/v3/sams/trade/cart/getUserCart`

### 产物
- `artifacts/order_capture_raw_20260806_200311.json`(金标准真机下单全链抓取)
- `artifacts/gold_v3_checkout_bodies.json`(settle/check/commit 金标准 body)
- `artifacts/ab_buynow_offline.json`(离线 token commit = OUT_OF_STOCK 铁证)
- `scripts/_ab_settle_probe.py`(buy-now A/B 脚本)
- `scripts/_capture_order_chain_readonly.py`(只读抓取,spawn 模式)
