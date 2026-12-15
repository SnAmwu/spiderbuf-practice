# 抖音 41.0.0 纯协议 feed 获取（已 e2e 验证）

> 版本锚点：App 41.0.0 (410017)，bundle `com.ss.iphone.ugc.Aweme`，aid=1128。
> 证据时间：2026-11-16 17:26–17:27（主机出网，不依赖设备/模拟器/浏览器）。
> 本文件记录**首个纯协议纯算 e2e 通过**：不依赖真机、不依赖抓包中间态（请求体为协议常量模板 + 随机 khronos），
> 签名头全部本地生成，服务端返回 200 + 真实 feed protobuf。

## 1. 结论

| 项 | 结果 |
|---|---|
| 请求 | `POST https://api3-core-c-lq.amemv.com/aweme/v2/feed/?<固定 query>` |
| 请求体 | 本地构造 JSON（336B compact）→ gzip（214B wire），`x-bd-content-encoding: gzip` |
| 签名 | x-khronos / x-argus / x-ladon / x-helios / x-gorgon / x-ss-stub **全部本地纯算** |
| 响应 | `200`，`content-type: application/x-protobuf`，484,158B（br），`x-tt-logid` 正常 |
| 数据 | 解析出 **10 条 aweme**（id/desc/create_time 完整，见 `artifacts/feed_f1_items.json`） |
| 依赖 | 无 cookie、无 ticket-guard、无 x-tt-dt、无 medusa —— 首页 feed 为游客级接口 |

样本响应：`artifacts/feed_f1_20261116_172723.bin`；解析结果：`artifacts/feed_f1_items.json`。

## 2. 签名算法（本文件相关部分）

```
kh  = unix 秒（请求构造时刻）
x-khronos = str(kh)
x-argus   = base64(LE32(kh))                 # 8 chars
x-ladon   = "AAAAAA=="                       # 4B 零
x-ss-stub = UPPER(MD5(plain_body))           # 有 body 才带；对 gzip 前明文计算
x-helios  = base64(r4_raw || KS32 ^ PKCS7(f"{kh}-712198790-1128"))
            M  = MD5(r4_raw || b"1128")
            key16 = nibrev(M[0:8].hex()).encode()   # libc++ LTC 定制 cipher key（16 ASCII）
            seed16 = M[8:16].hex().encode()
            KS32 = tk_r264_g_pure.ks32(key16, seed16)
x-gorgon  = "8404" + CE0[7]CE0[3]CE0[1]CE0[6] + CT20
            PT20 = MD5(query)[:4] || MD5(plain_body)[:4] || 00000000 || 01050a04 || BE32(kh)
            CT20 = _calculate(_initial(PT20, _addr_ba8(CE0)))
            CE0  = [05, pad_lo, 50, nonce_lo, 47, 1E, pad_hi, nonce_hi]
            pad ∈ {0x0000, 0x0148}（观测分布），nonce 为 2B 随机
```

实现：`scripts/g23_sign.py`（纯算头生成 + flows 逐字节自检模式 `--verify`）。
自检结果（346 flows）：helios 309/314、argus 314/314、ladon 314/314、ss-stub 172/255（失败均为抓包 body 缺失/被截断）；
gorgon 在无 body 的 GET 上逐字节命中，POST 需**精确的 gzip 前明文 body**（本次 feed 用 `json.dumps(..., ensure_ascii=False, separators=(',',':'))` 复原成功，
slot2 = `MD5(plain)[:4]` 与捕获值一致，`x-ss-stub` 也逐字节一致）。

## 3. 请求构造（feed）

- URL query 为协议常量集合（`feed_style=0&...&aid=1128&...`，见 `scripts/feed_fetch.py:FEED_QUERY`），
  真机上会有设备相关的 `device_id/iid/cdid` 等参数；**游客 feed 不要求这些**（本实现不发送）。
- 请求体为协议常量 JSON（`DEFAULT_BODY`），值均为客户端配置/固定枚举；服务端接受精简模板。
- header 集合：`content-type: application/json`、`x-bd-content-encoding: gzip`、`x-ss-dp: 1128`、
  `sdk-version: 2`、`passport-sdk-version`、`ttzip-version: 32785`、`x-tt-request-tag: n=0;s=0`、
  `x-tt-store-region: cn-hn`、`x-tt-store-region-src: did`、`user-agent: Aweme 41.0.0 rv:410017 ... Cronet`。
- 传输：HTTP/2（主机侧用 curl_cffi `impersonate="chrome"`，TLS 指纹与 Cronet 不完全一致但服务端接受；
  后续如需严格对齐可换 curl_cffi 的 cronet/或自建指纹）。

## 4. 可复现命令

```bash
# 1) 只构造不发送
.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\feed_fetch.py --url-only

# 2) 拉一次 feed（保存响应 bin + 解析）
.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\feed_fetch.py --tag=f1 --save-bin
.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\feed_decode.py projects\douyin_41_0_0\artifacts\feed_f1_*.bin

# 3) 签名头离线自检（对抓包 flows）
.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\g23_sign.py --verify projects\douyin_41_0_0\artifacts\flows_*.json
```

## 5. 边界与未解

- **可用性**：feed/游客接口已验证；**点赞/收藏/分享/关注需要登录态**（cookie/sessionid），未在本次范围内打通。
- **gorgon 逐字节覆盖**：无 body GET 100%；POST 需精确 plaintext body（本次通过 4 字节 slot2 反查确认了序列化方式）。
  抓包中 93/948 条 gorgon 失配为 TTNet security-block 复用/URL 归一化（xfer 报告 §2.4），不影响新构造请求。
- **x-medusa 未生成**：游客 feed 不要求；若具体接口强制 medusa，需要继续破（meta-static 在攻）。
- **设备画像/注册链纯算**：`docs/static_d_device_profile.md` 已给出 45/49 字段生成点，注册 e2e 尚未做（下一步）。
