# 数美在 Blued 主线的真实范围（2026-11-05 更正）

## 0. 结论先说

**Blued 注册链里没有数美验证码。** 之前把滑块的 `fverify` 当主线是走错方向。

证据（对 `projects/blued/artifacts/*.json` 全量抓包做 host/path 统计）：

| host | path | 命中次数 |
|---|---|---|
| `fp-it.fengkongcloud.com` | `/deviceprofile/v4` | 37 |
| `fp-it.fengkongcloud.com` | `/v3/cloudconf` | 32 |
| `api-fp-retry-bj.fengkongcloud.com` | （重试域） | 7 |
| `captcha1.fengkongcloud.cn` | `/ca/v1/conf`、`/ca/v1/register`、`/ca/v2/fverify` | **0** |

SDK 层也只出现 `SmAntiFraud` / `SmOption`（设备指纹产品），没有 `SmCaptcha` 的调用记录。

之前遇到的 `4036002 请填写正确的图形验证码` 是 **Blued 自己的图形码**，且已证明成因是
"未先调用 `POST /passport/device`"——先注册设备再发码即 200，与数美无关。

**所以主线上的数美工作 = 设备指纹上报（deviceprofile），不是验证码。**

## 1. deviceprofile 请求的真实字段

抓包里出现的请求体键（多份样本一致）：`boxId`、`smId`、`duId`、`data`、`rid`、`sdkver`（+ `organization`/`appId`/`os`）。

已闭合/已有结论的部分：

| 字段 | 状态 |
|---|---|
| `duId` | **已闭合**：IUNI `/i/mdna/report` 下发，AES-128-ECB(`6E48A7D2`+8×00)，请求体 zlib。见 `IUNI_DUID_SOLVED.md` |
| `smId` | 同 IUNI 链路下发（`iuni_new_device.py` 可批量生成不同值） |
| `boxId` / `box` | **未闭合**：64B 盒子，`pri` = RSA-1024(32B 小写随机 key)，`sid = ms- + arc4random()%100000`；64B 对称核在 CFF 函数 `0x104ba4098` |
| `data` | **未闭合**：设备画像载荷（压缩+加密），构造器 `0x104baffc4` |
| `rid` | 每次请求随机（32 hex 量级） |

## 2. 设备身份谱系（`artifacts/portrait_lineage.json`，同设备真实样本）

```
openudid          6955bd61444df995e772f9a7fbeb7ed559442c81
idfv              E3EBAEEB-4E28-470F-90EC-7DC3994B7069
cfuuid_keychain   1C2D1443-E373-45D0-9FB1-F265BFB4AE55
aaid              BFDC3F68-C325-AA87-FCA8-86B6D6342022
shuzilm_idfa      FB63A67B-1CC9-4E32-A42D-143A704332F2
duId              D2ki6WVt87KXF6oi5Cpq1rBGmL0Kpeq04uZOmSL0/UTnI21a   (48 chars)
shumei_pid        5C822352C5F3425894B269FB37EF998B                 (32 hex, deviceprofile 下发)
apns              8f946d407a0bc1679d7111cca5064bea533e5ca096d4a06b16b0d8eb7ad20b77
```

`shumei_pid` 属**服务端下发（③类透传）**：只要 deviceprofile 请求能被接受，pid 就是返回值，
不需要本地算法合成——这与 duId 的处置方式一致。

## 3. 顺带保留：数美验证码协议（已完全还原，非 Blued 主线）

滑块这条线在这一轮被彻底打通，换到别的产品（真用 H5 验证码的场景）可直接复用，见
`docs/SM_CAPTCHA_PROTOCOL.md`。核心结论：`/ca/v2/fverify`、9 个固定指纹、
`ox`/`sp`/`gt`/`or` 四参数各自的 key 与明文格式，全部由 Cloak 真实流量解密反推并用 5/5 样本验证。
