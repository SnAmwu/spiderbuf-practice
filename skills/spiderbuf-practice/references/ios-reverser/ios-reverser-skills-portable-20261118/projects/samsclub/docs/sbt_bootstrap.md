# sbt / ssk 会话材料（type ③）与首装 bootstrap

- **日期**: 2026-08-03
- **离线实现**: [`scripts/sams_client.py`](../scripts/sams_client.py)（`SbtSession` / `SamSession`）
- **实证**:
  - 真机 `sbtDict`: `artifacts/live_sbt_dump.json`
  - 登录态纯本地 get_ticket: `artifacts/get_ticket_e2e_local.json`（**code=Success**）
  - 响应头样例: `artifacts/device_ticket_20260803_183822.json`

## 1. 结论

| 材料 | 类 | 来源 | 用途 |
|------|----|------|------|
| `ssk` | ③ | 业务响应头 | AES 密文 → 解 `key72` |
| `siv` | ③ | 业务响应头 | AES IV（**16 ASCII**） |
| `srd` | ③ | 业务响应头 | base64 切片串 → 切 `KEY_TABLE` |
| `sbt` | ③ | 业务响应头 | 会话批次 ms 时间戳 |
| `k_sbt_local` | ① 本地 | 客户端写入时刻 | 与 `sbt` 比对是否 >20s 刷新 |

**没有客户端内置默认 ssk/siv/srd**（二进制搜无硬编码样本值）。  
**没有单独的“申请 sbt”接口**——任何带 `handleSbt:` 的业务响应（含 `get_ticket`）在头里下发四元组。

### 消费路径

```
HTTP 响应头 sbt/ssk/siv/srd
  → -[SCNetConfig handleSbt:] @ 0x10047e284
  → 校验四者皆非空 NSString
  → 若 ssk/siv/srd 变化 或 (new_sbt - k_sbt)/1000 > 20
  → -[SCNetConfig storeSbtModel:] @ 0x100478b4c
       → cryptoManager_setKey_ssk_siv_srd
       → SCAppStorage setSbtDict:  key "SCNetSbtDict"
```

启动：

```
-[SCCryptoBridge initCryptoManager] @ 0x10047875c
  → 读 sbtDict → setKey（空 dict 则 cryptoManager 无 key）
```

### 签名侧（空 key）

`configPublicRequestHeaderDic` 路径：内层 X 算不出时 **`st` 回落为 `"0"`**，并打点 `sams_request_calc_error`（仍发请求）。  
Swift 侧 `sub_101D54C34` 读 `sbtString`/`sbtLocalString` 做**时间窗**，空串走 `LABEL_25` 用当前 ms，**不阻断**组包。

## 2. 鸡生蛋（首装）

真·空装：本地无 `SCNetSbtDict` → 第一次签名要么 `st="0"`，要么拿不到合法 `key72`。

实战观察（本机 5.0.149）：

1. **ssk 极稳**：多次抓包 / dump 同一组  
   `ssk=B7uk/XvA…AmUU` / `siv=%8LpHj&20Kz@g1MF` / `srd=MTBfM18xNDhfOF8yMTVfNQ==`  
   → 更像**环境/版本级**材料，而非每设备每分钟轮换。
2. **get_ticket 成功响应必带回** ssk/siv/srd/sbt（见下 e2e）。
3. 离线批量路径：**一次采集种子三元组**（或任意成功响应）→ 之后所有伪造 device-id 都用该种子签 → 响应再 `apply_response_headers` 刷新。

> 若服务端日后按 device-id 绑定 ssk，则需先找到接受 `st=0` / 无签的 bootstrap 口；当前样本不支持“每设备独立生成 ssk”。

## 3. e2e 实证

### 3.1 登录态纯本地（种子 = 真机 sbtDict + auth-token + 本机 qimei）

```
GET https://api-sams.walmartmobile.cn/api/v1/sams/sams-user/user/get_ticket
headers: 全本地 sams_sign 计算（无 Frida/无浏览器）
→ HTTP 200
→ body.code = "Success", success=true
→ data.ticket / overTimeStamp
→ 响应头刷新 sbt/ssk/siv/srd
```

样本：`artifacts/get_ticket_e2e_local.json`。

### 3.2 真机 sbtDict 形态

```json
{
  "k_ssk": "B7uk/XvABfmIodzxSRejsUst132w/Mo6C5WBDahYPG2y2sUuHvTR7q7YFCj8AmUU",
  "k_siv": "%8LpHj&20Kz@g1MF",
  "k_srd": "MTBfM18xNDhfOF8yMTVfNQ==",
  "k_sbt": "1785758250171",
  "k_sbt_local": "1785758250171"
}
```

`derive_key72` → `11&^F&3^1W2xp)M&gzx$%&##zY&z4j^g`（与历史字节级一致）。

### 3.3 伪造 device-id + 空 auth-token（单次）

```
register_qimei(iPhone13,2) → device-id=31f21d5995e2d703f2d6221b00001ca1a803
seed 同上 ssk 三元组，auth-token=""
→ HTTP 200
→ body.code = AUTH_FAIL / msg=鉴权失败 / success=false
→ 响应头仍下发完整 ssk/siv/srd/sbt（与种子同值，sbt 时间戳更新）
→ sbt_updated=true
```

样本：`artifacts/get_ticket_forged_device_e2e.json`、会话快照 `artifacts/forged_device_session.json`。

**解读**：网关/签名层**不绑定** device-id↔ssk，伪造设备的 `st` 已被接受；`get_ticket` 业务层强制登录态。批量「设备身份」已可立户到签名会话；要 ticket 必须再走登录拿 `auth-token`。

## 4. 离线 API

```python
from sams_client import SamSession

# A. 从已有抓包/真机 dump 恢复（保登录验证）
s = SamSession.from_capture_seed(
    device_id="9dc03dd0...",
    auth_token="740d926b...",
    ssk="B7uk/...", siv="%8LpHj&20Kz@g1MF", srd="MTBfM18xNDhfOF8yMTVfNQ==",
)
r = s.send_get_ticket()   # 单次！失败立即停

# B. 新设备：QIMEI 注册 + 种子 sbt（批量主路径）
s = SamSession.bootstrap_new_device(
    model="iPhone12,1",
    seed_sbt={"k_ssk": "...", "k_siv": "...", "k_srd": "...", "k_sbt": "..."},
)
# s.device_id 已是新 q36；再 s.send_get_ticket() / 后续业务
req = s.build_get_ticket()  # 只组包不发送
```

刷新：

```python
s.apply_sbt_headers(response_headers)  # 或 ingest_http_response
s.save("session.json"); SamSession.load("session.json")
```

## 5. 关键地址

| 符号 | EA |
|------|-----|
| `-[SCNetConfig handleSbt:]` | `0x10047e284` |
| `-[SCNetConfig storeSbtModel:]` | `0x100478b4c` |
| `-[SCCryptoBridge initCryptoManager]` | `0x10047875c` |
| `SCAppStorage setSbtDict:` / key `SCNetSbtDict` | storage |
| Swift 组头 `sub_101D54C34`（sbtString/sbtLocalString） | `0x101D54C34` |
| `cryptoManager_setKey_ssk_siv_srd` | `0x1037C0DB8` |

## 6. 与批量注册总链

```
伪造指纹(idfv/model/beaconIdSrc)
  → POST snowflake/ola/ios → device-id=q36          [sams_qimei ✅ e2e]
  → 同盾 tongdunParam = b64(json(publicParams))       [sams_tongdun ✅ 包装层]
  → 种子 ssk/siv/srd（一次采集，type ③）              [本文]
  → sams_sign → 业务 API（签名会话已立）               [sams_client ✅]
  → 响应头回写 sbt 会话
```

**范围澄清（真机已登录时）**：

- 设备身份层 = QIMEI + sbt 种子 + st — **已纯本地**，不依赖再登录。
- 真机当前登录态只用于：采一份 `auth-token` / 验登录态 `get_ticket=Success`；**不是**批量伪造的前置。
- `get_ticket` 业务层要 `auth-token` 才给 ticket；空 auth 会 `AUTH_FAIL`，但网关仍收签并回 sbt。  
  批量「立设备指纹会话」不需要 ticket；只有要登录态业务接口时才带已有 `auth-token` 或另走登录协议（`sams_login.py` 仅骨架，默认不发）。

纪律：验证 **单次 / 间隔久 / 连续失败立即停**（防软封设备）。
