# 小红书设备注册链路 — 复现交付

> 目标: `POST https://as.xiaohongshu.com/api/v1/register/ios`(设备注册)
> 状态: ✅ **纯协议闭环** —— 采集 body 可重放 + 签名头全纯算,服务器 `result:0`
> 日期: 2026-08-07(真机 iPhone7P / iOS15.7.2 / 魔改 frida spawn 冷启动抓包)

## 链路背景

- 注册是 App **冷启动首波流量**之一(`as.xiaohongshu.com` 连接内,与 cfg/dvf/prb/profile 同连):
  `POST /api/v1/register/ios` → 200 `{"result":0,"success":true,"data":{"g":"<新gid>","v":false}}`
- **服务器每次注册下发新 `g`(x-mini-gid 56hex)**,客户端后续请求用它当 x-mini-gid / xy-common-params.gid / body.g → **注册就是 gid 轮换机**。
- 注册走系统 libboringssl **h2**(非 WebView),主进程 SSL_write/SSL_read hook 可完整捕获。

## 请求结构(抓包实样)

```
POST /api/v1/register/ios  (Content-Type: application/json)
签名头: x-mini-sig / x-mini-nsig / x-mini-s1 / x-mini-mua / x-mini-gid / xy-common-params
```
请求体字段:

| 字段 | 分类 | 说明 |
|---|---|---|
| `a` | ② | app_id = ECFAAF02(恒定) |
| `d` | ② 采集(811B b64url) | 设备信息加密 blob(tihalo 管线,重放有效) |
| `e.device_id` | ② | 设备 UUID,如 `4C0A25A5-AAAC-4DF4-AC42-C62C53F0A87F`(恒定) |
| `e.sid` | ② | `session.<digits>`(持久化,跨 launch 不变) |
| `e.uid` | ② | 40hex 安装标识(恒定) |
| `g` | ② | 当前 gid(上一次注册/启动下发,56hex) |
| `k` | ② | 64hex 设备 key(跨 launch 会轮换;与 mua.k 一致) |
| `p` | ② | `i`(恒定) |
| `s` | ② | 32hex 盐(跨 launch 会轮换;与 mua.s 一致) |
| `u` | ② | 40hex 安装 id(恒定;与 mua.u 一致) |
| `v` | ② | SDK 版本 2.2.27 |
| `vd` | ② 采集(36B b64) | 短密文 blob(重放有效) |

- `u` / `device_id` / `sid` / `uid` **设备级恒定**;`k` / `s` **跨 launch 轮换**(App 每次启动新生成,但同会话内恒定);`g` 随注册轮换。
- 响应 `data.g` = 新 gid,客户端下轮注册/请求使用。

## 复现方法(已 e2e 验证)

`scripts/e2e_register.py`:
- **Step1 原样重放**(采集全头+全 body) → `result:0` ✅ 证明 **d/vd 无强时效,注册请求可重放**
- **Step2 纯算签名头**(`XHSSigner` 换新 nonce/ts/counter,重算 sig/nsig/s1/mua,body 用采集) → `result:0` ✅ 证明 **签名纯算与采集 body 兼容**

输入: `capture/register_replay_input.json`(抓包提取的全量请求)
输出: `artifacts/e2e_register.json`(两次验证结果)

## 关键结论

1. **设备注册 = 可重放 + 纯算签名**,纯协议闭环完成,不需要设备在线。
2. 注册输入全部是 ② 采集项(u/device_id/sid/uid/k/s/g/d/vd) + ③ 运行时项(nonce/ts/counter),**无 ① 待逆点**——d/vd 直接采即用。
3. 服务器对 mua.k/s 与 body.k/s 的一致性无强校验(step2 用同 k/s 会话,但 nonce/ts 全新)。
4. 批量注册设备 = 采一组 (u/device_id/sid/uid/k/s/g/d/vd) → 纯算签名 → 逐个注册,每设备独立 gid。

## 相关资产

- 签名引擎: `scripts/xhs_sign.py`(XHSSigner)/ `gf_sig_engine.py` / `s1_xvm_interp.py` / `mua_crypto.py`
- 抓包: `hooks/ssl_capture_login.js` + `scripts/capture_login.py`(魔改 frida 27045 双进程)+ `scripts/parse_login_h2.py`
- 协议全貌: `docs/FINAL_STATUS.md`(签名还原交付)

## 设备伪造实验矩阵(2026-08-07,单次请求,防风控)

| 实验 | 构造 | 响应 | 结论 |
|---|---|---|---|
| Step1 重放 | 全真机(头+体) | `result:0` + 新 g | 注册可重放,d/vd 无强时效 |
| Step2 纯算签名 | 真机 body + 纯算签名头 | `result:0` + 新 g | 签名纯算与采集 body 兼容 |
| Forge-1 换k | 随机 k + 真机 d | 500 `ZipException` | 服务器用请求 k 派生密钥解 d;换 k 解出垃圾明文 |
| Forge-2 纯算d | 随机 k + mua管线造 d | 500 `failed to decrypt data` | **d 管线 ≠ mua 管线**(PEER/KDF 不同) |
| Forge-3 真机材料 | 真机 k/s/u/d/vd + 新 device_id/sid/uid + 随机 g | `result:0` **但 g 为空** | 服务器解出 d 身份 = 已注册设备,不再下发 gid |

**核心结论**: `d` 是设备身份锚(服务器能解出并判重)。批量伪造每台伪设备**必须自造独立 d**(独立身份 → 独立 gid);真机 d 复用只能拿到空 g。d 管线 = AES(deflate(JSON)),key 由请求 k 派生(疑似另一条 X25519 ECDH),AES/deflate 均自实现(CC/libz hook 零命中),IDA 定位中(`binary_analysis/` 待补)。
