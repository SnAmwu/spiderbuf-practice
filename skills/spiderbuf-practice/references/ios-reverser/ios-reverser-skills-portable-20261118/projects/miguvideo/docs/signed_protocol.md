# 带 sign 的接口 — 本地纯协议

> 不连真机。e2e 各接口只打成功路径，失败不换参连打。

## 已打通

### 1. 搜索 `jadeiteapp.migu.cn/search/spotlight`

| 项 | 值 |
|---|---|
| `sign` | `SHA256(appVersion \|\| uiVersion \|\| "miguvideo" \|\| timeStamp)` |
| 对拍 | 抓包 4/4 + 本地新 `timeStamp` e2e `code=200` |
| 样本 | `6.6.25` + `I3.65.0` + `miguvideo` + `20260820222857` → `83e75398…` |

`sid` / `deviceId` 不进 sign。`hotword` 同一条。

### 2. 播放 `webapi.miguvideo.com/gateway/playurl/v3/play/playurl`

H5/www 通道，公开 wasm 公式，本地对拍 `signN` **等于** 52pojie 样本 `d91b0887…`。

| 字段 | 公式 |
|---|---|
| `signN` | `MD5(timestamp \|\| contId \|\| clientId \|\| wasm_crypt_key(0cbb070e0c0f07020aba0e0cbb0aba01))` |
| `devId` | AES-CBC，key=`wasm_crypt_key(0e0f0cb7…)`=`829a0f2989cc46dd`，IV=8 随机字节的 hex ASCII，明文=`clientId`，url-safe Base64 |
| nibble 表 | `[3,5,7,0,15,10,13,1,11,14,4,6,9,12,8,2]`，`out=(t[hi]<<4)\|t[lo]` |

e2e：`contId=722208612` → `code=200` + m3u8。防盗链：

1. `GET …/factor/miguvideo/www`（密文用网关 AES-ECB 解）
2. `factor` 再 AES-CBC(key=`1ed7f236e8eedfe1…`[:16], iv=0) → seed
3. `ddCalcu` 双向抽 `puData` + 插入 4 字符 + `_s002`

本轮 seed=`9,7,4,1,2`，`sv=10012`。

喜剧页的 iOS `pID`（如 `713683269`）走 **www** 会 `403 COPYRIGHT_TERMINAL_INVALID`——签是对的，终端版权不对。

## 未打通（不标已还原）

`POST play.miguvideo.com/playurl/v1/play/playurl` 的 `sign`+`salt`+`devId`：

- 形态像 MD5 + 8 位盐 + 64B url-safe b64
- **不是** 上面那条 H5 `signN`（用 header `clientid` / `sdkceid` / salt 全 miss）
- 头里还有 `hbkey`（128 hex，像 SHA512），响应 `playurlhbkey=clientid##ts`
- 冷启动 crypto 两轮都没再打到这条，没有新 oracle

**不要**用猜的 `sign` 打 iOS v1。

## 入口

```bash
.venv\Scripts\python.exe projects\miguvideo\scripts\signed_client.py
```

`signed_client.py` 只打搜索 + H5 playurl。产物：`artifacts/signed_local/`。
