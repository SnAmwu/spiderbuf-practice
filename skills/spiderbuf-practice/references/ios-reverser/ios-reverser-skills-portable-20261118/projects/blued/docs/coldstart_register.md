# Blued 冷启动抓包（2026-08-19）

魔改 `systemagentd@27045` spawn `com.danlan.xiaolan`，90s。jsonl：`capture/blued_20260819_151722.jsonl`。

## 设备注册（业务）

| 接口 | proto | 栈 | 结果 |
|---|---|---|---|
| `POST https://argo.blued.cn/passport/device` | h2 | 系统 `libboringssl.dylib` | 200 |
| `POST https://argo.blued.cn/blued/device_token` | h2 | 同上 | 401（`Authorization: Basic Og==`，未登录） |

`/passport/device`：JSON 只有字段 `_`（约 14KB ciphertext）。响应 `code=200`，`data[0]._` 仍是密文，带 `request_id`。
HTTP 头无自定义 sign；UA 含 `iOS/180847_8.84.7_8022_2421`。

`/blued/device_token`：`_` + 明文 `device_token=apple:…`；`channel=a0001i`。

精简摘录：`artifacts/register_apis.json`。

## 链路有没有漏

| 路径 | 静态 | 本轮冷启动 |
|---|---|---|
| 系统 BoringSSL | 有 | **主路径**：全部 150 次 SSL 都在 `libboringssl.dylib`（h2+h1） |
| `OpenSSL.framework` | 已装、已钩 | **0 次** SSL_read/write |
| `Tquic.framework`（TnetQuicRequest 7 个符号已钩） | 已装、已钩 | **0 次** QUIC 明文事件 |
| UDP | sendto/recvfrom 已钩 | 只有 DNS：`8.8.8.8:53`、`223.5.5.5:53`，无 :443 QUIC |
| Apple `libquic.dylib` | 启动后加载 | 无对应 UDP :443 |
| TCP `connect` | 已钩 | 只见到 `8.8.8.8:53`（业务 TCP 走 Network.framework；SNI/`nw_endpoint_create_host` 已覆盖） |

结论：首启设备注册走 **系统 TLS + h2 → argo.blued.cn**，自带 OpenSSL / 腾讯 TQUIC 本轮未承担注册。

## 旁路 SDK（同一次冷启动）

- 数美 DNS：`fp-it.fengkongcloud.com`（**仅解析，无 TLS/SNI**）——风控画像主体，见 `fp_sdk_shumei_shuzilm.md`
- 数盟 DNS：`idfa2.shuzilm.cn`（同上）——广告可信 ID / IDFA，不是风控画像
- IUNI：`global-iuni.checktrustworthiness.com` `/i/idcc|idaa/report`（本轮唯一完整风险上报）
- AAID：`aaid.uyunad.com/v1/getaaid`
- 个推 / 个验：`ido.gepush.com`、`sdk-open-phone.getui.com`
- 其它：百度 sofire/地图、Bugly、QQ Connect、有赞、`social.irisgw.cn/users/tags`

`_` 已拆：Bangcle AES 信封 + 设备指纹 JSON，见 `underscore.md`。请求加解密与 `encryptToken` 均已离线对拍（`bangcle_block.py` / `verify_encrypt_token.py`）。宿主编排见 `register_portrait.md` §1.6。
