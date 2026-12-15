# 咪咕视频 6.6.25 动态参数谱系

> 样本：`capture/migu_20260821_132853.jsonl`（SSL）+ `capture/migu_crypto_20260821_134129.jsonl`（CC/RSA oracle）。
> 判官：离线公式 vs 抓包逐字节；未对拍的不写「已还原」。

## 已对拍（①）

| 字段 | 出现位置 | 公式 | 生命周期 | 验证 |
|---|---|---|---|---|
| `l_s` | 几乎所有业务头 | `MD5(l_t \|\| clientid)` 小写 hex | 随 `l_t` 一次启动 | 两轮冷启动：`1787290136+1d60f081…` → `c45a5359…`；`1787290893+1d60f081…` → `5c0e5b54…` |
| `l_t` | 同上 | 启动 unix 秒 | 进程内不变 | 明文 |
| `csessionid` | 同上 | `clientid` + `idfv` + `UUIDv4`（无连字符拼接两段 UUID） | 每请求变最后一段 | 多条正则拆分成立 |
| 搜索 `sign` | `jadeiteapp.migu.cn/search/spotlight` · `hotword` | `SHA256(appVersion \|\| uiVersion \|\| "miguvideo" \|\| timeStamp)` | 每请求（跟 `timeStamp`） | 抓包 4/4 + 本地 e2e `code=200` |
| H5 `signN` | `webapi…/playurl/v3/play/playurl` | `MD5(ts\|\|contId\|\|clientId\|\|wasm_key)`，见 `docs/signed_protocol.md` | 每请求 | 公开样本字节对拍 + e2e `722208612` `code=200` |

搜索公式示例：

```
SHA256("6.6.25" + "I3.65.0" + "miguvideo" + "20260820222857")
= 83e75398bca09feebd2f4755740f4c729d9fcad7942c35f7f972a4e256c66163
```

`uiVersion=I3.65.0` 来自搜索 query，不是 App 的 `6.6.25`。

## 结构已拆、算法未闭合

| 字段 | 出现位置 | 已看清 | 未闭合 |
|---|---|---|---|
| 活动 `sign` | `v.miguvideo.com/videoActivity/*` · `authen/videoResolutionQuery` · 部分任务 check | 长 Base64；`getUserActivityTags` 两轮冷启动 **同一 sign**（请求体只有 idfa）；oracle 见 `MD5(json + "ad80dd7982f994ad4b64f45a879d4381" + unix)` | 该 MD5 **没有**对上 query `sign`。RSA 钩到的是统一认证 SDK（`enccnonce`，256/128B），不是这条 |
| iOS `playurl` `sign`+`salt` | `play.miguvideo.com/playurl/v1/play/playurl` | 32 hex + 8 位盐 | **不是** H5 `signN`；冷启动未再打到，OPEN |
| iOS `playurl` `devId` | 同上 | 64B url-safe b64 | 与 H5（ascii-hex IV）形态不同，密钥未对上 |
| `mrule` body | `POST vmesh.miguvideo.com/mrule/check` | 整段 Base64 密文，176/112B，`%16==0` | 不是 `MD5(body)`；CC AES 密钥对不上这段密文；同进程 MD5 过带 `encryptBlock` 的下发 JS → **更像 JS 加解密** |
| `ensign` | `mrule/check` 头 | 32 hex，每请求变，跟 `timestamp` 一起 | 不是 body 的 MD5 |
| `250822`+`clientid`+`hRna5KGh2FJ3wJYC` | 仅出现在 CC_MD5 输入 | `YYMMDD \|\| clientid \|\| 固定盐` | 输出 `06c390df…` 未在 HTTP 字段里对上 |

## ② 指纹 / 本地身份（采一次即可）

| 字段 | 值（本机本轮） | 说明 |
|---|---|---|
| 头 `clientid` / `l_c` | `1d60f081c873428b9592feffa30dc421` | 本地持久。落盘：AES-256，key/iv 由 `MD5(reverse(bundleId))` 的 hex ASCII 派生。bundle `com.wondertek.hecmccmobile` 反转 `elibomccmceh.ketrednow.moc` → MD5 `76c4c233cff435850fd0537659935675`，key=该 32 字符，iv=前 16 字符。解密明文即 clientid。oracle 已见 |
| `sdkceid` | `27fb3129-5a54-45bc-8af1-7dc8f1155501` | 会话级 UUID |
| `idfv` / csession 中段 | `CD8AA171-94EF-4E9F-932D-2F641BD755A6` | 系统 IDFV |
| 搜索 `deviceId` | `1F43CD5CEAC3470DBF535ED8FF52E353` | 另一套 32 hex，≠ clientid |
| 活动 query `clientId` | `e51fc138-7070-4a5f-8200-bdb304bff6fc` | **不是** 头里的 clientid |
| 鉴权 query `clientId` | 与 `sdkceid` 相同 | |
| `idfa`/`imei` | 全 0 | ATT 未授权 |
| `login_deviceId` cookie | `08ec5a78-516a-4830-a815-26622692eabc` | |

本地还有一组 AES-128 key=`f12736f108084cfc0bf41a434cf1af2d`，解密出 `{"idfv", "model", "zts"}`、idfa 字符串——**本地 KV**，不是请求体。

## ③ 透传 / 每请求随机

| 字段 | 说明 |
|---|---|
| Cookie `MIGU_UID` / `REMEMBER_CODE` | 同值 UUID，当会话票 |
| `buss_id` | 每请求 32 hex，请求 ID |
| `csessionid` 末段 | 每请求 UUIDv4 |
| 搜索 `sid` | 每请求 64 hex，未进 `sign` 公式 |
| 搜索 `timeStamp` | `YYYYMMDDHHmmss`，**是 sign 输入** |

## 喜剧 display 页

`GET display-sc…/display/v3/static/cca27f7a…` **没有** query `sign`。只有上表公共头。`responseencryption=false`。

进页会顺带打 `mrule/check`（body 加密 + `ensign`），那是规则引擎，不是楼层数据接口。

**本地纯协议已打通**（2026-08-21）：独立 `clientid`/`idfv`（非真机）+ `l_s=MD5(l_t+clientid)`，页 + 12 楼层均 `code=200`。见 `docs/comedy_protocol.md`。

## 明确排除（三方，不是咪咕业务签）

- `encrypt-amber-da` / `amber_push_2019@`：推送 SDK AES
- `AFD1AFB1A0B18488` / `BCBAB985074BE499`：其它 SDK
- `MGUnionAuthSDK` RSA + `enccnonce`：统一认证
- 穿山甲 / 友盟 / 支付宝 `s` / 淘宝 UT

## 复现入口（仅已对拍）

```bash
.venv\Scripts\python.exe projects\miguvideo\scripts\gen_known_signs.py
```

## 下一步（若要闭合 OPEN）

1. **playurl**：再 spawn，点播一条，crypto hook 对上 `sign` 的 digest 输入。
2. **mrule**：hook 下发 JS 的 `encryptBlock`，或对 `ensign` 做 timestamp 单变量。
3. **活动 sign**：对 `keepAlive`（带 timestamp、sign 会变）抓计算现场；`getUserActivityTags` 可能本地缓存。
