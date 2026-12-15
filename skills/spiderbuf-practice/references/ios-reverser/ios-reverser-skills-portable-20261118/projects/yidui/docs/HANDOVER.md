# 交接与收尾手册 — 伊对签名链

面向接手者。当前状态：RcSign / YiDuiToken / STS sign / 字段级 AES / X-Sign-Signature **已完成**；
TLS 指纹（JA3 / JA4 / ALPN）已与真机全等。剩余待办只有登录/建号（需真实手机号）。

---

## 1. 已交付内容与自检

```bash
cd F:/ProBlemObjectSet/ios_reverser_opus
.venv/Scripts/python.exe projects/yidui/scripts/audit_delivery.py     # 交付一致性审计
.venv/Scripts/python.exe projects/yidui/scripts/sign_yidui.py selftest # 31 项断言
.venv/Scripts/python.exe projects/yidui/scripts/pure_rcsign.py --verify      # 8/8
.venv/Scripts/python.exe projects/yidui/scripts/pure_legacy_token.py --verify # 35/35 + 1/1
.venv/Scripts/python.exe projects/yidui/scripts/test_tls_fingerprint.py  # JA3/JA4/ALPN 对拍
```

全绿即基线正常。任何一项失败先查 `docs/PURE_ALGO_PROGRESS.md` 对应迭代。

---

## 2. X-Sign 逐字节验证（已闭合，2/2）

> 状态更新：该缺口已闭合。HMAC key = 密钥协商下发的 `secret`（实测对任意新设备均为
> `demo-secret-key-v2-32bytes!!`），且**空值头需从规范串剔除**。两个抓包样本均逐字节命中
> （`artifacts/xsign_vectors.json`）。下列材料保留作复核与再生样本用。

### 2.1 为什么需要输入

`X-Sign-Signature = base64(CCHmac-SHA256(UTF8(secret), UTF8(canonical)))`。
HMAC 对称，没有 `secret` 就无法与线上值比对；而 `secret` 是服务端用客户端临时 RSA 公钥加密下发的（`data.key` 256B），私钥每次启动现场生成、不落盘。

### 2.2 需要的材料

| 材料 | 位置 / 获取方式 | 约束 |
|---|---|---|
| `secret` | Keychain：`kSecClassGenericPassword`、`service=com.mltech.requestsignature`、`account=key_info`，值 JSON 的 `secret` 字段（明文） | 一次授权读取；与目标请求属同一 `expireAt` 周期 |
| ≥3 组样本 | 每次启动产生 1 条 `POST /v2/devices`（唯一非豁免路径）。同 key 周期内多次启动共用同一 `secret`（Keychain 持久化，约 28 天） | 同一请求同字节总计 ≤3 次 |

### 2.3 验证命令

```bash
.venv/Scripts/python.exe projects/yidui/scripts/pure_xsign.py \
  --verify-capture projects/yidui/capture/coldstart_run1/flows.jsonl \
  --secret '<secret>' \
  --allow CodeTag,MemberId,Channel,Apikey
```

预期输出：
```
path=/v2/devices ts=1793123358113
expected=UzDyhYeT9egXhaAriPhOJ1wbxpt0D0kIGK9UNKZ1Hpw=
computed=<同值>
byte-exact=MATCH
```

### 2.4 若不匹配：按顺序排查

| # | 假设 | 单变量改法 |
|---|---|---|
| 1 | 白名单不是 `extra_headers` 全量 | 试 `--allow Codetag,Memberid,Channel,Apikey` 的其它子集 |
| 2 | 空值 header 被丢弃 | 从 spec 的 `headers` 删除 `MemberId` |
| 3 | headers 段分隔符不是 `&` | 参考 `G_canonical_determinism.md` 复核 0x4977dc |
| 4 | bodyMD5 用的是 `X-Sign-Track` 预传值而非现算 | 用 `body_md5_hex` 字段直接注入抓包值 |
| 5 | ts 用了 `timeOffset` 校正 | 用 `x-sign-ts` 原值（当前实现已是） |
| 6 | 规范串字段顺序不同 | 对照 `D_signature_core.md` §3.2 逐段核对 |

每次只改一个变量，记录结果到 `docs/PURE_ALGO_PROGRESS.md`。

### 2.5 若凑不够 3 组

- 同一 App 安装、同一 `expireAt` 周期内重复冷启动，每次都会发一条 `/v2/devices`；
- 或登录后触发非豁免接口（`/v3/me/*`、`/v3/moments` 等在 `domains` 内、不在 `exempt_paths`）；
- 不得为了凑样本篡改请求或重放一次性材料。

---

## 3. 其它低优先级未闭合项

| 项 | 现状 | 收尾方式 |
|---|---|---|
| STS `sign` 仅 1 组样本 | 公式 `md5(channel+device_id+version+timestamp)`，字段序靠语义定序（4! 全排列唯一） | 登录后再抓 2 组同周期样本 |
| `LoginToken` 非空形态 | 旧版 token 的第 6 段，当前恒空 | 登录态样本 |
| 字段级 AES 明文结构 | 算法与常量已知，无样本 | 触发验证码/实名/地理请求 |
| 422 vtable 槽 `0x1d0` | 两跳虚调用，槽内方法静态不可判 | 一次设备断点（纯定位） |
| `public_key` ENC 容器 | 735B 变长密文，疑 SM2/ECIES | 不投入，不阻塞 |

---

## 4. 设备与状态说明

本轮取证期间做过的状态变更：

| 变更 | 影响 | 恢复 |
|---|---|---|
| 清空 `me.yidui` data 容器（一次） | `device_id`、SDK `DeviceId` 重新生成 | 不可逆；如需干净首启可重复此操作 |
| 冷启动 spawn 注入（两次，各 150s） | 进程已退出，未修改二进制 | — |
| 未做的操作 | 未重装、未删 Keychain、未改网络、未改系统设置 | — |

设备信息：iPhone 7 Plus / iOS 15.8.8 / UDID `RETIRED_DEVICE_UDID` / palera1n rootless。
**注意**：项目 `CLAUDE.md` 记录的主设备是 iPhone X（iOS 16.7.15，`d40b43a0…`），本轮该机不在线，实际取证对象为 7 Plus。

Frida：项目魔改 `coreservd` 固定 27045；relay 命令行 UDID 需与本轮一致。

---

## 5. 文档地图

| 需求 | 先读 |
|---|---|
| 纯算法结论与用法 | `docs/DELIVERY_FINAL.md` |
| 设备注册 / 密钥 / 风控审计 | `docs/DEVICE_ENROLLMENT_AUDIT.md` |
| 每一步怎么得出的（含被推翻的假设） | `docs/PURE_ALGO_PROGRESS.md`（25 次迭代） |
| 传输 / 网络全链 | `docs/SIGN_AND_TRANSPORT_20261028.md`（签名部分已被 v2 取代） |
| SDK 清单与上报覆盖 | `docs/SDK_INVENTORY_AND_COVERAGE.md` |
| 各专项指令级证据 | `binary_analysis/{D,E,F,G,H,I,J,K,L,M,N}_*.md` |
