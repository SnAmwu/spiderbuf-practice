# nice 设备注册纯协议谱系（5.9.64.20）

判官：`POST /Product/listTabBody` 响应 `code=0` 且 `data.list` 非空。  
离线对拍：`scripts/test_nice_sign.py`（iOS 抓包 ≥3，当前 18/18）。  
**不跑 VM / 不补环境 / 运行时不连真机。**

e2e（2026-08-31 19:32，单次）：独立 `did=661acd06…` → init 下发 `nuid=rBAAC2qVZj6y…` → launch `code=0` → **listTabBody `code=0` / 18 条商品**。产物 `artifacts/protocol_e2e_20260831_193215.json`。

## 字段

| 字段 | ①②③ | 来源 | 算法 / 生命周期 | 单变量 |
|---|---|---|---|---|
| `nice-sign-v1` digest | ① | 本地 | `swap(SHA1(nibble(flatten(json))+dest)[8:40])`；`dest=swap(MD5(nonce+MD5(swap(did))+SALT))`；SALT=`8a5f746c1c9c99c0b458e1ed510845e5` | 18/18 抓包 digest 逐字节 |
| nonce | ① | 本地 | 16 hex / 8 随机字节 | 每请求新 |
| body JSON | ① | 本地 | 明文；flatten=排序 `k=v`，嵌套 dict 递归、空 list=`k=` | 同上 |
| `appv` / `ch` | ① | 静态 | `5.9.64.20` / `AppStore_5.9.64.20` | 常量 |
| `ts` | ① | 本地 | unix 毫秒 | — |
| `did` | ② | 本地生成 | MD5(随机)，keychain 持久；**禁复用真机 did** | 缺则 init 带新值 |
| `seid` | ② | 本地生成 | 每会话 MD5(随机) | — |
| `openudid` | ② | 本地生成 | 32 hex，只进 launch body | 与 prefs OpenUDID 不是同一个 |
| 机型 `dt/osv/sw/sh` | ② | 合成档 | 与芯片档配对的常量，非实验室 ID | — |
| 传感器 `a_*/g_*` | ② | 合成 | 首装可用 0 | — |
| `nuid` Cookie | ③ | `/common/init` Set-Cookie | 16B，客户端不造 | 后续请求透传 |
| `sm_dt` | ②/③ | 数美 | 首页链可空；非本协议必经 | 本交付不打数美 |

## 注册序

1. `POST /common/init` body `{}`，无 Cookie，`sm_dt` 空 → 下发 `nuid`
2. `POST /common/setDeviceSetting` `deviceId=did`
3. `POST /common/launch` 带 `openudid` + Cookie nuid
4. `POST /Product/listTabHeadV2` `{}`
5. `POST /Product/listTabBody` 潮玩 recommend（判官）

## 未声称

- 数美 / 友盟：旁路，不是首页判官输入。SDK 谱系见 `docs/sdk_lineage.md`
- `nice-sign-v1` 以外的通道指纹（ClientHello）：本 API 走标准 HTTPS
- 登录态写接口：未测，禁止把首页 e2e 升成「全站已还原」
