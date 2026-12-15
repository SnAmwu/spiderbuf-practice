# 山姆 — 设备注册 / get_ticket / 公共头（登录态动态）

- **日期**: 2026-08-03
- **样本**: `capture/sams_ticket_20260803_183822.jsonl`
- **摘要**: `artifacts/device_ticket_20260803_183822.json`
- **脚本**: `scripts/capture_device_ticket.py` + `hooks/device_ticket_hook.js`
- **约束**: spawn 冷抓，**未清 mmkv/prefs/Cookies**（登录态保留）

## 1. 核心结论

1. **业务注册入口确认**：登录态下  
   `GET https://api-sams.walmartmobile.cn/api/v1/sams/sams-user/user/get_ticket`  
   → `code=Success`，下发 **`data.ticket` + `data.overTimeStamp`**（③ 服务器透传值）。
2. **公共头由 `SCNetConfig -configPublicRequestHeaderDicWithRequest:` 组装**（源路径  
   `SamClub/Util/Network/SCNetConfig.mm`）。
3. **`device-id` 本地稳定**：`9dc03dd0235974c37183588c00001bf1a70c`（36 位 hex = 18 字节），  
   与 OpenUDID / `fc_uuidForDevice` **均不同**；当前 artifacts 的 prefs/mmkv **未存该明文** → 疑 Keychain 或加密 KV，生成算法待 IDA。
4. **请求侧另有一套签名/会话材料**（不只 device-id）：`n` / `st` / `t` / `p` / `X-UNIQ` / `treq-id` / `device-token` / `auth-token`。
5. **响应下发计算材料**：`ssk` / `siv` / `sbt` / `srd`（与二进制常量 `k_ssk`/`k_siv`/`k_sbt`/`k_srd` 对应），  
   失败串 `sams_request_calc_error` → 后续请求可能用这组 key 做本地 calc。

## 2. get_ticket 完整样例（登录态，code=0 基线）

### Request

```
GET /api/v1/sams/sams-user/user/get_ticket HTTP/1.1
Host: api-sams.walmartmobile.cn
apptype: ios
language: CN
User-Agent: SamClub/5.0.149 (iPhone; iOS 15.7.2; Scale/3.00)
device-os-version: 15.7.2
device-name: iPhone9,4
device-type: ios
device-id: 9dc03dd0235974c37183588c00001bf1a70c
app-version: 5.0.149.0
system-language: CN
rcs: 2
zoneType: 1
sy: 0
sny: c
spv: 2.0
p: 1656120300
t: 1785753503202
n: 8B12E99524E94953A9C6BDEC0CA4F4B3
st: 9ea464569dd642b98039a206a6648a2e
X-UNIQ: nFDi6w9cv5e815jCwRSDzA==
treq-id: cfedb5736fcc4d3e8d472aa5a5445dd2.101.17857535031660000
auth-token: 740d926b981716f4a79f053d960a992f78f5adfd750a5d11b1ab3614ea61e563759c240784b390a28f9d1a3f88fb7dfa4c75c26141f8ce11
device-token: v2:<base64...>
latitude / longitude: 实数或 null
Local-Latitude / Local-Longitude: null
```

### Response

```
HTTP/1.1 200
Set-Cookie: auth-token=<同上>; Max-Age=7200; Domain=qq.com; Path=/
srd: MTBfM18xNDhfOF8yMTVfNQ==
sbt: 1785753503772
siv: %8LpHj&20Kz@g1MF
ssk: B7uk/XvABfmIodzxSRejsUst132w/Mo6C5WBDahYPG2y2sUuHvTR7q7YFCj8AmUU

{
  "data": {
    "ticket": "vwysAOInMgKNgLtRFlJIHM9sdTDVjR0M0gEvYGqo3k8=",
    "overTimeStamp": "1785796703773"
  },
  "code": "Success",
  "success": true,
  "requestId": "cfedb5736fcc4d3e8d472aa5a5445dd2.101.17857535031660000",
  "traceId": "3d4d1d2521ccde43"
}
```

> ticket 在 mmkv 七鱼 key 里也出现过同类 base64，业务 ticket 与客服 ticket 可能同源格式、不同用途。

## 3. 字段分类（签名原则 §1）

| 字段 | 分类 | 说明 |
|------|------|------|
| `device-id` | ② 设备指纹/本地生成 | 18 字节 hex；生成待还原；持久化位置待找 |
| `fc_uuid` / `treq-id` 前缀 | ② FCUUID | prefs `fc_uuidForDevice=cfedb573…`；`treq-id={uuid}.{seq}.{ts_us}` |
| `auth-token` | ③ 登录会话 | 112 hex；请求头 + 响应 Set-Cookie；Max-Age=7200 |
| `data.ticket` | ③ get_ticket 下发 | base64 + overTimeStamp |
| `device-token` | ②/③ 推送/设备令牌 | `v2:` + 长 base64（TPNS/自研） |
| `n` | ① 或 nonce | 32 hex 大写，像 UUID 去横线 |
| `st` | ① **疑似签名** | 32 hex 小写（MD5 长） |
| `t` | ① 时间戳 ms | 与 treq-id 时间同源量级 |
| `p` | ①/常量 | `1656120300` = 二进制旁 `k_sbt` 区常量之一 |
| `X-UNIQ` | ① 随机 16B | base64 → 16 bytes |
| `ssk/siv/sbt/srd` | ③ 响应下发 | 供后续 `sams_request_calc`；**先打接口再喂算法** |
| OpenUDID / Qimei / Turing / 同盾 | ② 旁路指纹 | 不进业务 `device-id` 头 |

## 4. treq-id 规则（已实证）

```
treq-id = {fc_uuidForDevice}.{monotonic_seq}.{timestamp_us?}
例: cfedb5736fcc4d3e8d472aa5a5445dd2.101.17857535031660000
```

- 前缀 = prefs `fc_uuidForDevice`（32 hex，FCUUID 库）
- 中段 = 启动后递增序号（样本从 101 起连续）
- 末段 = 微秒/混时戳级数字
- 与响应 `requestId` **相同**

## 5. 冷启动业务链（登录态，本轮实测）

顺序（SSL HTTP/1.1，api-sams）：

1. `GET .../sams-user/user/get_ticket` ← **注册/会话票**
2. `POST .../configuration/portal/getConfig`
3. `POST .../configuration/portal/getGrayConfig`
4. `POST .../goods-portal/spu/queryNewDetailsGoods`
5. `POST .../merchant/basicsConfig/getH5SearchSwitch`
6. `POST .../adapter/gray/getGrayConfig`
7. `POST .../configuration/portal/cnConfig/getTraditionalCnConfig`
8. `POST .../configuration/portal/getGrayPageConfig`
9. 以及 `user/tag/user_select`、`queryAdgroup`、`getSuspensionImg`、`activity/taskreport` 等

并行 SDK：友盟 `utoken.../updateZdata`、Bugly、阿里云 PNS、`aloha.../disaster/recovery/key`、Beacon H2。

## 6. device-id 静态线索

| 项 | 值 |
|----|-----|
| 组装点 | `-[SCNetConfig configPublicRequestHeaderDicWithRequest:]` |
| 头名常量 | `device-id`（及 device-type/name/token、X-UNIQ、treq-id、tversion…） |
| 相关库 | FCUUID（`fc_uuidForDevice`）≠ device-id |
| 选择子 | `generateDeviceId`（字符串命中，归属类待 IDA） |
| 本地 prefs | 有 OpenUDID / fc_uuid / qimei_ticket / Turing HistoryTicket；**无** device-id 明文 |
| 形态 | 36 hex chars，稳定跨请求 |

## 7. 签名/calc 下一步（ios-protocol-signature）

优先级：

1. **hook / 还原 `st` 与 `n`**：对照 `t`、`p`、path、device-id、auth-token 是否 MD5/HMAC  
   - 二进制已有 `CC_MD5` / `CCHmac` / `getSignWithParam:appSecret:`
2. **消费响应 `ssk/siv/sbt/srd`**：与 `k_*`、`sams_request_calc_error` 交叉；看后续请求是否变换 `st`
3. **device-id 生成**：IDA 跟 `configPublicRequestHeaderDicWithRequest:` ← 读 device-id 来源；  
   Keychain `SecItemCopyMatching` / MMKV 加密 key 扫描
4. **`device-token` v2**：是否 TPNS token 包装
5. e2e：**单次**验证，先存本文件 code=Success 基线；禁止高频错签

## 8. 复现抓取

```bash
# 魔改 frida 27045 relay 已开时：
.venv/Scripts/python.exe projects/samsclub/scripts/capture_device_ticket.py 60
# 禁止清 mmkv/Preferences/Cookies
```

ObjC runtime hook（SCNetConfig 直接打返回字典）在 frida17 上需 `Module.getGlobalExportByName`；已修 `hooks/device_ticket_hook.js`，SSL 路径已足够拿到全量头。
