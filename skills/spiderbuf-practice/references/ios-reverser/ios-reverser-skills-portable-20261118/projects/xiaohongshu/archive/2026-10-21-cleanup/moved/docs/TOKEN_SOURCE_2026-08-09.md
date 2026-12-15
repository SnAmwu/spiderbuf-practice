# XYSS Shield Token 来源 + mua/d 签名机制(2026-08-09 重大修正)

> 本文推翻 `XYSS_TOKEN_ALGO.md` 的核心结论(token 非本地生成)。该旧结论是 `run_shield_token_origin.py`
> 用 **Thread.backtrace(FUZZY) hook 触发反检测**导致的 SETTOK=0 假象。

## ★TL;DR(核心结论)

1. **token 是本地确定性生成的**(SETTOK 在 0s,首个网络请求在 2s 之后)。非硬件墙、非服务器下发。
2. **shield(token)已验证有效**:真机 did+token+ShieldSigner → homefeed **status=200(不是 406)**。token+ShieldSigner 链路通了!
3. **mua 的 session priv 是会话级稳定**(实测:同一 session 内多个 mua 的 k/s 完全相同 `b7583a5a92db...`/`f9b95673...`,非每请求 ephemeral)。**但跨 launch 可能重新生成**(旧抓包 k=`454ee4f7` ≠ 现 `b7583a5a`,疑 fresh install 重置)。
4. **对伪造利好**:伪造设备 register 用 priv P → 后续请求用同一 P → 自洽,服务器认 register 时注册的 pub。(-100 是因我用随机 priv 不匹配真机已注册的 session pub。)
5. **唯一阻塞 = 为伪 device_id 拿到匹配 token**。token 本地生成、确定性,生成算法待逆。

## homefeed 验证结果(2026-08-09)

真机材料:`did=4C0A25A5-...` `gid=7c918a2e...` `token=hkzTMLrOTwLp...` `dev_u=0000000050c87063...`(版本 **2.2.32** 非 2.2.27)
- status=**200**(shield 接受!非 406)→ token+ShieldSigner 有效 ✓
- code=-100 "登录已过期" → 因 mua 用了**随机 priv**(不匹配真机 session priv `b7583a5a` 的私钥)→ 验签失败。**非 shield 问题**。
- 真机 session priv 提取失败:X25519(sub_10284908C)40s 未触发(keyiv 疑缓存复用/持久化加载,mua init 不重跑);priv 全局 0x14E9A490 读零(临时 buffer 用后清)。
- 待:抓 session priv(内存搜 pub k=`b7583a5a...` 定位存储→附近找 priv),或走伪造自洽 priv 路径。

## 关键操作学习(★省大量时间,反复踩坑得出)

| hook 方式 | 结果 |
|---|---|
| `Thread.backtrace(FUZZY)` 在任意 hook 里 | **必崩** — 小红书检测到 → app abort token 生成。抓调用栈必须用 HW 断点或 IDA 静态,不能用 frida backtrace hook |
| `Interceptor.replace` ObjC 方法 IMP | abort(反 tamper) |
| ObjC-bridge `import` + 网络活动 | 网络静默(反检测) |
| **纯原生 IMP hook**(libobjc C API `class_getClassMethod`+`method_getImplementation`)+ SSL(libboringssl)+ **无 backtrace** | ✅ 安全,token 正常生成 |
| SecItemAdd hook | 触发反检测(单独也崩) |

**安全 hook 黄金组合**(`working_combo.py` 验证):delKC(CF API) + currentToken IMP + setToken IMP + SSL_write/read,**全程不调 Thread.backtrace**。

## token 结构(已确认)

- token = `base64(keychain xy_sc_sh_tk 的 96 字节)`。实证:旧 token `4JF52phc...`=base64(keychain `E09179DA...`);现 token `hkzTMLrOTwLp...`=base64(`864cd330bace4f02...`)。
- keychain `xy_sc_sh_tk`(96B 二进制,agrp `6E5E8VY4L7.app.share` 共享组)+ `xy_sc_sh_tk_k`(36B = device_id UUID)。
- ShieldSigner(`shield_crypto.py`)CBC 解密 token → 96B 会话材料 → HMAC(消费侧,已纯算 61/61 对拍)。
- currentToken = `[qword_115331960 copy]`,**有内存缓存**(删 keychain 后仍返回旧值)。

## setToken: / currentToken 链(IDA, build 9380855/9.38, imagebase 0x100000000)

- `+[XYSSHandle setToken:]` IMP = **sub_10B116898**:base64 token 串 → `sub_10FDFBE40`(initWithBase64EncodedString)解码 96B → `sub_107C17A84` 验证 → `sub_100E23588` 派发写全局 `qword_115331960`。
- `+[XYSSHandle currentToken]` = `[qword_115331960 copy]`(thunk: stub@0x10001e43c→...→sub_100E1F094→block sub_100E2342C)。
- token 加载(从 keychain):sub_100E23E24(ensure-loaded)→ sub_100E2401C → sub_100E2396C(SecItemCopyMatching)→ sub_100E1F25C(base64+setToken)。
- **0s 本地生成路径**:setToken: 由 objc_msgSend 动态派发调用,代码调用者待定(setToken: selector 有 58 处引用多为其他类 setToken:)。ASSNetworkCoordinator / sub_10A0691C4 是误报(其他类的 setToken:)。

## mua / d 签名机制(ephemeral,自包含)

mua init = **sub_102824728**(每请求调):
```
arc4random_buf(&unk_114E9A441, 0x10)        // salt 16B (ephemeral)
v13 = [xmmword_1155FB20E, xmmword_1155FB21E] // PEER1 = 0x09 00...00 (32B)
arc4random_buf(&unk_114E9A490, 0x20)        // priv 32B (ephemeral!) ★
sub_10284908C(priv, PEER1, byte_1145525CE)  // X25519(priv, 0x09)→output1
sub_10284908C(priv, PEER2, byte_1145525F7)  // X25519(priv, c9b68adc...)→keyiv ★
```
- **PEER2 = `c9b68adc9a607bd108c7b7bba0dd6b5a9eba716fb6027b52c861b838cae63637`**(@0x1155FB22E,32B)— d 字段/mua 的 X25519 peer,与 d_cipher 工作一致。
- priv(@0x114E9A490)静态全零(BSS,运行时 arc4random 填,用后清零)→ **读不到存档 priv,也不需要**:每请求新生 ephemeral priv。
- keyiv = X25519(ephemeral_priv, PEER2)[:16]=AES key, [16:32]=AES iv。
- d 字段 = b64url(AES-128-CBC(keyiv_key, keyiv_iv, zlib(env_json)))。
- **结论**:mua/d 签名纯本地自包含,伪设备直接生成 ephemeral priv 即可,**`xhs_sign.py`/`mua_crypto.py` 已实现**(dev["priv"] 每设备新生)。

## device_id ≠ IDFV

- device_id = `4C0A25A5-AAAC-4DF4-AC42-C62C53F0A87F`(= keychain xy_sc_sh_tk_k)
- IDFV = `569E23A0-9AC7-4D88-BCA2-70BADB3AEC34`(`[UIDevice identifierForVendor]`)
- **两者不同** → device_id 不是 IDFV 派生,是独立随机 UUID(keychain 存)。
- 改 keychain xy_sc_sh_tk_k(device_id)→ token 不变。但 app 可能从别处读 device_id(非 keychain 副本)→ 未真正改到 device_id 源。**device_id 源文件待找**。

## 待解(下一步优先级)

1. **token 是否 = f(device_id)?** 改 device_id **源**(非 keychain 副本)→ 看 token 变不变。若变 → 伪 device_id 即得新 token(oracle 路径)。
2. **device_id 源文件**:非 keychain xy_sc_sh_tk_k(改它无效),非 IDFV。疑 mmkv/file/其他 keychain 项。需定位 app 从哪读 device_id。
3. **0s token 生成函数**:setToken: 的动态调用者(用 HW 断点抓,非 frida backtrace)。
4. 若 token 与 device_id 无关(纯 install 绑定)→ 伪设备需"换 install 身份",可能需改多个稳定指纹。

## 文件索引

- 实证抓包(SETTOK 0s + SSL): `capture/token_gen_combo.json`
- h2 解码器(preface 法): `/tmp/decode_h2v2.py`
- 安全 hook 脚本: `/tmp/working_combo.py`(复刻即可复现 token 生成)
- 旧文档(static 地址有效,结论段作废): `docs/XYSS_TOKEN_ALGO.md`
- ShieldSigner(消费侧,可用): `scripts/shield_crypto.py`
- mua/d 签名(自包含,可用): `scripts/xhs_sign.py` + `scripts/mua_crypto.py`
