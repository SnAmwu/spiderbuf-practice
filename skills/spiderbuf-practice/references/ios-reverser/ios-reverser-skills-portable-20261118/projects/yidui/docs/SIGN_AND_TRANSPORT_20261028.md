# 伊对 8.6.700 — 传输/网络全链 + 签名链拆解（第二轮）

> ⚠️ **本文的签名链部分已被 `DELIVERY_FINAL.md`（v2）取代**。仍有效的部分：传输/网络全链拆解（§1–§2）、两套签名头并存的事实、RcSign 的长度/前缀统计。
> **已被推翻的结论**：
> 1. §5「MLSign 使用 CryptoSwift」→ 实际走 CommonCrypto（CCHmac-SHA256 + CC_MD5）。
> 2. §6「RcSign = 16B 前缀 + 分组密码，明文未知」→ 实际已完全解出（AES-256-CBC，key=SHA256(静态串)，iv=静态 hex，明文为设备信息 JSON），8/8 逐字节验证。
> 3. §5 所列「MLSign 唯一 vtable 项」等地址因 base 换算错误偏移 0x4000，以 v2 文档为准。

日期：2026-10-28
设备：iPhone 7 Plus / iOS 15.8.8 / UDID `RETIRED_DEVICE_UDID…`（实际在线机；CLAUDE 记录的 iPhone X 本轮不在线）
样本：`me.yidui` 8.6.700 (build 3)，主二进制 sha256 `fa3e42a5…17a97`

本轮做了两件事：
1. 按"清缓存 + 冷启动"重抓一次首启全链（`capture/firstlaunch_clean_run1`）
2. 用签名头写入点 + 栈回溯把 MLSign 的签名调用链定位到函数级

---

## 1. 采样状态与覆盖

清缓存前：data 容器 6.9 MB（含上一轮生成的 UserDefaults/MMKV/Heimdallr 等）。
清缓存后：4.0 KB（仅 `.com.apple.mobile_container_manager.metadata.plist`）。
App 进程已停止，再 spawn 注入。

| 指标 | coldstart_run1 | firstlaunch_clean_run1 |
|---|---|---|
| 事件 | 1068 | **1182** |
| 二进制块 | 686 | **682** |
| 请求流 | 49 | 见 §2 |
| 签名头写入（带栈） | 未采 | **224 次** |
| 密码学原语命中 | 13 | **18** |
| 错误 | 0 | 0 |

> 上一轮未清缓存时也抓到了完整注册链；清缓存后重跑确认链路可复现，且拿到了签名时刻的调用栈。

---

## 2. 传输 / 网络全链拆解

### 2.1 四层观察点与实际覆盖

| 层 | Hook | 结果 |
|---|---|---|
| L1 DNS | `getaddrinfo` / `res_send` / `res_search` | 命中的域名全集（见 2.3） |
| L2 BSD socket | `socket/connect/connect$NOCANCEL/connectx/sendto/recvfrom/send/recv/write/read/setsockopt/getsockopt/close` | TCP 明文预览 + UDP 载荷 |
| L2.5 Network.framework | `nw_connection_create` / `nw_connection_start` | 逻辑 host:port 全量 |
| L3 TLS | `libboringssl.dylib` 的 `SSL_write` / `SSL_read`，附 SNI/ALPN/fd/peer | **明文全量**（308 条/轮） |
| QUIC | 仅 UDP sendto/recvfrom | 只拿到密文包头；NIMQuic 无 `SSL_*` 导出 |

关键事实：**业务接口全部走 HTTP/1.1（Alamofire/CFNetwork → libboringssl）**，只有风控/埋点/AASA 走 h2，IM 长连接走 QUIC。

### 2.2 协议分布（coldstart_run1，49 流）

- HTTP/1.1：42 条（`api.520yidui.com` 19、`apmplus.volces.com` 8、`a.gdt.qq.com` 4、`data.520yidui.com` 3、`mazu.m.qq.com` 3、`upc.zztfly.com` 3，其余各 1）
- h2：11 条流（`sc-sa.miliantech.com` 5、`sc-sfo.520yidui.com` 1、`analytics.oceanengine.com` 1、`dig.bdurl.net` 1、`api-adservices.apple.com` 1、`market.520yidui.com` 1、`cdn-api-auth.zztfly.com` 1）
- UDP/QUIC：272 包（fd 23 / fd 43，`AF_SYSTEM` socket，NIM 自研 QUIC，密文）

h2 用 hpack 4.2.0 完整解出（脚本 `scripts/decode_h2.py`），产物 `capture/coldstart_run1/h2_decoded.jsonl`：

```
GET  sc-sa.miliantech.com/config/iOS.conf?project=yd_production&app_id=me.yidui
POST sc-sa.miliantech.com/sa?project=yd_production            ×4（神策服务端埋点，gzip+base64 data_list）
GET  sc-sfo.520yidui.com/api/v2/sfo/user_popup_configs?distinct_id=4B330116-…
GET  cdn-api-auth.zztfly.com/api/initSecCdn/2/3c463b8387a34/me.yidui
GET  market.520yidui.com/clicks/feedback/ASA?adGroupId=…&attribution=1
POST analytics.oceanengine.com/sdk/app
GET  dig.bdurl.net/q?host=analytics.oceanengine.com&…
POST api-adservices.apple.com/api/v1/
```

神策 `data_list` 实际内容已解（首启事件）：`AppInstall` / `$AppStart` / `$AppRemoteConfigChanged` / `$AppViewScreen`，`anonymous_id = $identity_idfv = 4B330116-2918-407A-9F2D-6A1D12E99FCD`。

### 2.3 域名全集（DNS 实测）

`api.520yidui.com`、`data.520yidui.com`、`market.520yidui.com`、`sc-sa.miliantech.com`、`sc-sfo.520yidui.com`、`apmplus.volces.com`、`a.gdt.qq.com`、`mazu.m.qq.com`、`analytics.oceanengine.com`、`dig.bdurl.net`、`api-adservices.apple.com`、`upc.zztfly.com`、`cfgc.zztfly.com`、`cdn-api-auth.zztfly.com`、`log-auth.zztfly.com`、`yidui-android.cn-hangzhou.log.aliyuncs.com`（HTTP:80 明文）、`gslb.live.126.net`、`www.apple.com`。

### 2.4 首启业务链（不变，复现确认）

```
POST /api/v1/signature/key   → 200  密钥协商（public_key: ENC:…）
POST /v2/devices             → 200  设备注册（body 仅 device_id=0000…）
GET  /v3/aliyun/sts?device_id=…&sign=…&timestamp=…  → 200
GET  /v3/page_config/getPageConfig, /v3/config/*, /v3/ab_test/* …
POST data.520yidui.com/stats/events, /recom/report/simple
```

---

## 3. 两套签名体系（实测头集合）

清缓存首启中 `setValue:forHTTPHeaderField:` 共 224 次，字段分布：

```
DeviceId×19  Apikey×18  RequestTimestampInMs×18  Timestamp×18  Noncestr×18
YiDuiToken×18  Codetag×18  mas×18  Channel×18
RcSign×11  Brand×11  DeviceToken×11  OsVersion×11
X-Sign-Signature×1  X-Sign-Ts×1  X-Sign-Nonce×1  X-Sign-SDK-Version×1  X-Sign-Key-Version×1
```

| 体系 | 头 | 覆盖 |
|---|---|---|
| 旧 token | `YiDuiToken`(32 hex) + `Noncestr`(32 字符) + `Timestamp`(秒) + `RequestTimestampInMs` + `Apikey` + `Codetag` + `mas` | 普通 API 18 条 |
| MLSign v2 | `RcSign` + `X-Sign-Ts`(毫秒) + `X-Sign-Nonce`(UUID) + `X-Sign-Key-Version: v2` + `X-Sign-SDK-Version: 0.1.0.beta5` + `X-Sign-Signature`(32B) | 签名拦截器覆盖的 11 条 |

注意：代码里的头名是 **`RcSign`**（首字母大写），线上小写是解析时归一化的结果。
`X-Sign-Signature` 只出现在 `/v2/devices`（`mas:1` 路径）。

---

## 4. MLSign 模块结构（运行时类清单，`objc_copyClassNamesForImage`）

镜像内 6889 个 ObjC 可见类，其中签名相关 9 个：

```
PodsDummy_MLRequestSignature
MLRequestSignature.MLSignManager
MLRequestSignature.MLSignInterceptor
MLRequestSignature.KeyRepository
  └ KeyRepository.HedgedState       (私有)
  └ KeyRepository.UnfairLock        (私有, P33_5C0EEDD2…)
  └ KeyRepository.OnceFlag          (私有, P33_F6BD6C3B…)
MLRequestSignature.EventReporter
YDTCBasicFunctions.SignManager
```

配套静态库（同镜像）：**`CryptoSwift`** 全套（`AES` / `HMAC` / `MD5` / `SHA1` / `SHA2` / `SHA3` / `ChaCha20` / `Poly1305` / `GCM` / `CMAC` / `CBCMAC` / `Scrypt` / `Blowfish` / `Rabbit` / `OCB`）。
另有 `SAAESCrypt` / `SAECCEncryptor`（神策）、`IMSignKeyTools`、`MLIM.MLIMRequestInterceptor`。

> 这解释了上一轮 CommonCrypto hook 空手：MLSign 不做 CommonCrypto 封装调用，走 CryptoSwift（纯 Swift 实现）。

二进制常量：标准 AES S-box `0x44a6270`、逆 S-box `0x44a63ac`；**标准 SM4 S-box 三份** `0x443a960` / `0x443fc78` / `0x44a73c0`（首 32B 与标准表逐字节一致，256B 熵 8.0）。
`adrp+add` 直接引用这三个地址的代码扫描为 0 —— 说明表通过 `adrp+ldr` 或数据区指针间接取用（下一步用 IDA 的 data xref 补）。

---

## 5. 签名器地址图（本轮核心成果）

签名头写入点的栈回溯（模块相对地址 RVA，模块基址 `0x1004a0000`）：

```
X-Sign-Signature ← 0x489e38
X-Sign-Ts        ← 0x489e84
                   0x486220   ← 组装全部 X-Sign-* 头
                   0x487770
                   0x486888
                   0xfe218    (网络层)
                   0xa884e8 → 0xa893f8 → 0xfdf08 → 0xfe658 → 0x11af2c → 0x119c78 → 0x37bb0

RcSign           ← 0xa88410 → 0xa893f8 → …  （与普通业务头同一写入路径）
Apikey/Noncestr/YiDuiToken ← 0xa88410 → …
```

已反汇编确认：

- `0x489d80–0x489e9x` 是**签名头组装函数**：依次构造
  `X-Sign-Signature`（串 `0x104953560`）、`X-Sign-Ts`（小字符串字面量 `0x2d58/0x6953/0x6e67/0x542d/0x73` = `"X-Sign-Ts"`）、`X-Sign-SDK-Version`（`0x104953580`）、`X-Sign-Key-Version`（`0x1049535a0`）、`X-Sign-Nonce`。
  进入前先调 `0x1004936b8`（SDK ready / key 有效性判定），不通过则跳到 `0x100489fe0` 分支。
  各值来自对象 ivar：`+0x38`、`+0x240/0x248`、`+0x250`、`+0x258`、`+0x260`。
- `0x4861cc` 起是一个包装函数：先读全局 `0x105751e90` 判断是否已初始化，再调 `0x100488e00(x0=obj, x1=0, x2=0x1000000000000000, x3=0, x4=0, x8=x19)`，随后按 `w21&1` 分流，并构造 `"X-Sign-Response"`/`"X-Sign-Resign"` 一类字面量。
- `0x48fbc8`（MLSignManager 唯一 vtable 项）、`0x4810cc`（KeyRepository）、`0x486134`/`0x48fba8`（MLSignInterceptor）经反汇编均为 Swift 的 `deinit`/destroy 桩，不是业务逻辑（说明这些类的方法多为非 vtable 分派或静态）。

---

## 6. RcSign 结构分析（离线，仅用抓到的样本）

11 条 RcSign 样本，两种长度：

| 长度 | 字节 | 条数 |
|---|---|---|
| 320 hex | 160 | 2 |
| 160 hex | 80 | 9 |

规律：
- **前 16 字节固定**：`0935fb475d659362929381f905f5b464` 在 3 条样本中重复（不同请求、不同时间）。
- 尾部随请求变化。
- 有两条样本（`2acaad2c…51fe53e6…`）**完全相同** —— 说明同参数/同缓存窗口下结果确定。

长度约束：80 = 16 + 64，160 = 16 + 144，两者都满足 **`前缀(16B) || k×16B`**，与「IV + 分组密码密文」一致（SM4/AES-CBC）。
结合同镜像内 SM4 S-box ×3、`sm4CBCEncryptData:withKey:iv:`/`sm4ECBEncryptData:withKey:` 选择子，最可能的形态是：

```
RcSign = hex( IV(16B) || SM4-CBC(key, IV, canonical_request_string) )
```

`X-Sign-Signature` 32 字节 = HMAC-SHA256 或 SM3（CryptoSwift 提供 HMAC-SHA2）。

> 这两个都是**结构假设**，未做密钥与明文验证，交付时按"未闭合"标注。

---

## 7. 已证 / 未证

### 已证（实测或强静态）

- 首启设备注册三接口链路可复现；清缓存后完全一致。
- MLSign SDK 为零依赖外部的 Swift 模块，随主二进制静态链接 CryptoSwift。
- 签名头由 `0x486220` 组装，值来自 `0x489e38`/`0x489e84` 两个 getter。
- 签名链路完整调用栈（见 §5）。
- RcSign 前 16B 固定、长度按 16B 对齐、存在同值复用。
- 二进制含标准 AES + 标准 SM4 S-box（3 份）。
- 传输三栈全覆盖：HTTP/1.1 明文 42 条、h2 明文 11 流、QUIC 密文 272 包。

### 未证（纯算还原的剩余缺口）

1. `0x487770` / `0x486888` / `0x488e00` 内部真正的密码学调用与 key 来源（需反汇编或 unicorn）。
2. S-box 的实际取用点（`adrp+ldr`/数据指针，需 IDA data xref）。
3. RcSign 的 canonical string 具体拼接（method/path/query/body/ts/nonce 的顺序与分隔符）。
4. 密钥协商：`public_key: ENC:`（735B）与响应 `key`（256B，v2）的算法与派生关系。
5. `X-Sign-Nonce` 与 `X-Sign-Signature` 的输入范围。
6. QUIC/NIM 通道内容（密文，未解）。

---

## 8. 纯算还原路线（下一步，按性价比排序）

1. **反汇编 `0x487700–0x487900` 与 `0x488d80–0x489000`**（capstone 已就绪，脚本 `scripts/dump_region.py`）。目标是找 CryptoSwift 的 `HMAC`/`SHA2`/`AES` 入口与 key 的 ivar 偏移。
2. **用 unicorn 模拟 `0x4861cc` 这个包装函数**：以捕获到的对象快照为入参，观察输出是否等于当次 `RcSign`。对象在 `x19`，字段偏移已从反汇编拿到（+0x38/+0x240…）。
3. **数据区 xref**：`adrp+ldr` 指向 S-box 的指令，定位 SM4/AES 实现；IDA 打开可一次性给出。
4. **对拍**：拿到算法后用 11 条 RcSign + 1 条 X-Sign-Signature 做逐字节验证；不足则再抓一轮（每次清缓存）。
5. **密钥协商**：hook `SecKeyCreateRandomKey` / `SecKeyCreateEncryptedData` 在 `/api/v1/signature/key` 请求时刻，抓 keypair 生成与 ENC 封装。

---

## 9. 证据文件

| 内容 | 路径 |
|---|---|
| 清缓存首启全链 | `capture/firstlaunch_clean_run1/events.jsonl`（1182）+ `blob_*.bin`（682） |
| 首轮冷启动 | `capture/coldstart_run1/`（1068 / 686 / 49 flows） |
| h2 解码 | `capture/coldstart_run1/h2_decoded.jsonl` |
| 签名头 + 栈 | `capture/firstlaunch_clean_run1/events.jsonl` 中 `tag=hdr` |
| 反汇编 | `scripts/dump_region.py` |
| S-box xref | `binary_analysis/sbox_xrefs.txt`（本轮为 0 命中） |
| 类清单 | 见 §4（运行时 `objc_copyClassNamesForImage`） |

脚本：`scripts/static_xrefs.py`、`scripts/dump_symtab.py`、`scripts/dump_region.py`、`scripts/decode_h2.py`、`scripts/full_trace.py`、`scripts/sign_trace.py`。
