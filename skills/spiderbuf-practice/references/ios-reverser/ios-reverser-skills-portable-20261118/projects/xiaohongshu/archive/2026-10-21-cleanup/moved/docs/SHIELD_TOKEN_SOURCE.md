# 小红书 shield 头 hmac_token (XYSSHandle.currentToken) 来源分析

> 目标: 让伪造设备能自己取 shield token, 补上 homefeed 的 shield 头(跨过 HTTP 406)。
> 状态: **来源判定完成(服务器首装下发, 铁证)**; **下发端点未定位**(App 运行时不获取, 需首装抓包); shield 算法已接入 `xhs_device.py`(有 token 即带 shield)。

## 执行摘要(一句话)

- **shield token 是 XYSS 安全 SDK 的 hmac_token, 服务器在首装时按 device_id 一次性下发, 设备绑定, 持久化在 keychain, 之后永不重新获取。**
- 伪设备要自己的 token, 必须走首装激活流程(端点待定位)。App 已安装态下无法触发 token 获取(实证: token 真空后 App 50s 内完全不获取)。
- **当前阻塞**: 下发端点未定位 → 伪设备无法纯协议取 token → homefeed 仍 406。
- **已就绪**: shield 算法(`shield_crypto.ShieldSigner`) + xhs_device.py shield 接入; 备份/恢复脚本; 首装抓包脚本(定位端点用)。

---

## 1. token 存储机制(铁证)

keychain (SecItemCopyMatching dump, agrp=`6E5E8VY4L7.app.share`):

| acct | svce | v_Data | 含义 | cdat / mdat |
|------|------|--------|------|-------------|
| `xy_sc_sh_tk` | `com.xinying.kysvc.tk` | 96 字节 raw 二进制 | **= base64-decode(currentToken)**; getter 再 base64-encode 还原成 currentToken 字符串 | cdat==mdat==2026-07-10(安装日, **从未更新**) |
| `xy_sc_sh_tk_k` | `com.xinying.kysvc.tk` | 36 字节 ASCII | **device_id** UUID(如 `4C0A25A5-AAAC-...`) | cdat=安装日, mdat 偶尔更新 |

存储格式验证(字节级):
```
currentToken 字符串 "4JF52phcdJ7sQQi8..."  (128 base64 字符)
  → base64-decode → 96 字节 raw (头 e09179da985c749e...)
  → 存 keychain xy_sc_sh_tk 的 v_Data
读取(currentToken getter): v_Data → base64-encode → "4JF52phc..." 字符串
```
- `xy_sc_sh_tk` = xy security shield **token**; `xy_sc_sh_tk_k` = ...token **key**(=device_id, shield 算法的 key 参数)。
- identifier(`+[XYSSHandle identifier]`) 返回固定串 `"ss_handle"`(SDK 标识, 非 device_id)。

实证脚本: `hooks/shield_storage_probe.js` + `scripts/run_shield_probe.py`(dump 全 keychain + NSUserDefaults + currentToken)。
备份: `capture/shield_storage_backup.json`(可恢复)。

## 2. token 在 SDK 的行为(静态 + 动态)

静态(IDA, 砸壳二进制 discover.decrypted, imagebase 0x100000000):
- `+[XYSSHandle currentToken]` → thunk 链 → `sub_100E1F094` → 同步派发 block → `[<qword_115331960 内存对象> copy]`。**读内存对象, 不直接读 keychain**。
- `+[XYSSHandle setToken:]` → `sub_10B116898`(a1=token) → 类型检查 → `sub_107C17A20`(NSData, persist=1) → `sub_100E1F25C` → 异步 block 写 keychain (`com.xinying.kysvc.tk` svce)。
- `+[XYSSHandle setup:build:key:]` → `sub_10B116634`(key=deviceId); OLLVM 混淆, 调 `sub_107C09EA0/sub_107C09EA8`。
- `+[XYSSHandle flushCache]` → **真删 keychain `xy_sc_sh_tk`**(实证 SecItemDelete 触发), 但不清内存 token 对象。
- `+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]` → `sub_10B116A4C` → OLLVM 函数指针(off_114AE67E8 偏移) → 生成 shield 头; token=nil 时返回默认值。
- 类方法 IMP 都是 stub(0x10001e4xx)→thunk(0x107C17Axx)→真实现; setToken 只经方法表走 objc_msgSend(无直接 bl 调用点), 静态找调用者难。

动态实证:
- spawn 冷启动后 currentToken 立即可读(`4JF52phc...`, 与历史一致) → token 在启动时从 keychain load 进内存对象。
- 普通启动**不触发 setToken**(已 hook, SETTOK=0) → token 已持久化, 不重获。
- full_chain.jsonl(mitmproxy 解密抓包)里 token `4JF52phc` **只在 crash 上报 body 出现 8 次**, 从不在任何响应里 → 抓包会话期间 token 不下发。

## 3. 来源判定(4 个动态实验, 铁证)

设计: 强制让 App 处于"无 token"状态, 观察它是否重新获取(setToken / SecItemAdd xy_sc_sh_tk / 网络)。所有实验 hook: setToken 真实现(sub_10B116898) + currentToken(sub_100E1F094) + SecItemAdd/Update/Delete + SSL_read/Write 全量。

| 实验 | 操作 | SETTOK | SEC_ADD(xy_sc_sh_tk) | currentToken | 网络 | 结论 |
|------|------|--------|----------------------|--------------|------|------|
| 读拦截 | hook SecItemCopyMatching 对 xy_sc_sh_tk 返回 -25300 | 0 | 0 | 内存旧值(App 狂重试读 keychain) | 有 | App 读 nil 不获取, 只重试 |
| 清 device_id+token | 拦截 xy_sc_sh_tk 和 xy_sc_sh_tk_k 都返回 nil | 0 | 0(token); **xy_sc_sh_tk_k 重生成** | 旧值(内存) | 有 | device_id **本地生成**(随机 UUID 重写), token 仍不获取 |
| flushCache+重 setup | rpc 调 [XYSSHandle flushCache] + [setup:build:key:] | 0 | 0 | before==after(内存未清) | 有 | flushCache 删 keychain, 不触发重获 |
| **真空(critical)** | flushCache 已删 keychain token → spawn 新 App(不拦截)观察 50s | **0** | **0** | **全 nil**(n=1..5) | 67 W / 149 R | **App 在 keychain+内存双真空下, 整个启动完全不获取 token** |

**真空实验是判定性铁证**: keychain 无 token + 内存无 token(新进程) → App 跑 50s, 发了 67 请求/149 响应, 但**完全不调 setToken、不写 token keychain、currentToken 始终 nil**。149 个响应里无任何 token 形态(88-128 base64)或 token/hmac/tk/kysvc 关键词。

### 判定结论

**shield token 是服务器一次性下发(首装时), 不是设备本地生成。** 铁证:
1. **device_id 本地生成**(清了能重生, SecItemAdd xy_sc_sh_tk_k); **token 不本地生成**(双真空下 App 完全不生成/不写)。
2. token 96 字节**不透明随机二进制**, 设备绑定(forge did + real token → 406) = 服务器签发特征。
3. App **无运行时获取 token 的代码路径**(真空 50s 不获取); token 必由外部(服务器)在首装一次性事件写入。
4. register/ios 响应**只有 g(gid) + v**, 不含 token → 首装下发点不是 register/ios。

## 4. 下发端点(未定位)

App 已安装态下无法触发 token 获取(实验 3/4), 故无法在运行时抓下发。端点候选(首装流程, 均需首装抓包验证):
- `as.xiaohongshu.com/api/v1/dvf/gch/ios`(设备验证, FIELD_ANALYSIS 提到下发 r 票据) — token 可能在此或配套接口下发。
- `as.xiaohongshu.com/api/v1/cfg/ios` / `profile/ios` / `prb/ios` — 首装 onboarding 序列。
- 专门的 device activation 接口(未在已登录态抓包中出现)。

**定位方案(下一步)**: 卸载重装触发真首装 + 全量 hook 抓 setToken 调用栈 + SSL, 在 setToken 触发时回看最近 SSL_read 响应 = 下发端点。脚本已就绪(`hooks/shield_fresh_install_capture.js`, 记录 setToken 时 recentR_n 最近响应序号)。

风险: 卸载重装丢登录态。建议: 抓到端点后立即恢复登录(或用小号首装)。

## 5. 伪造方案

### 当前状态(阻塞)
- 伪设备(homefeed)缺 shield → **HTTP 406**(实测: `xhs_device.py` homefeed status=406, body code:0 但无 items)。FIELD_ANALYSIS 之前"homefeed code:0"是只看 body code 忽略 HTTP status 的误判。
- token 服务器下发 + 设备绑定 → 伪设备不能自己造 token, 必须从服务器拿。
- 端点未定位 → **伪设备目前无法纯协议取 token** → homefeed 阻塞。

### 方案分层(拿到端点后)
1. **纯协议(目标)**: 定位下发端点 E → 伪设备 register(g="")→gid → 调 E(device_id=forge_did + 签名) → 响应取 token → 存(喂 ShieldSigner) → homefeed 带 shield → 200。
   - 写 `scripts/shield_token_fetch.py`: 伪设备 register 后调 E 取 token, 注入 `XHSDevice.shield_token`。
2. **采集兜底(过渡)**: 每真机采一组 (device_id, token)(`scripts/run_shield_backup.py` dump), 喂给"借用该真机身份"的会话。**注意 token 设备绑定**: 只能用采来的 (did, token) 配对, 不能与伪设备 forge did 混用(实测 forge did + real token → 406)。规模 = 可采真机数, 非批量。

### 已就绪: xhs_device.py shield 接入
`XHSDevice.__init__(..., shield_token=None)`:
- `shield_token=None`(默认): 不带 shield 头(行为同前, 受保护端点 406)。
- 设了 `shield_token`: `signed_headers` 自动用 `ShieldSigner(device_id=self.did, hmac_token=shield_token, build, app_id)` 生成 shield 头附加(懒加载 signer, 白盒 AES 会话材料只解一次)。
- `to_dict/from_dict` 含 shield_token(持久化)。

验证: 真机 did+token → shield 头 `XYAAEAAg...` (len=134, XY 开头, 与 shield.md 一致)。

```python
dev = XHSDevice.fresh()
dev.register()                       # 拿 gid
dev.shield_token = fetch_token(dev)  # 待: 端点定位后实现 fetch_token
r = dev.get("rec.xiaohongshu.com", "/api/sns/v6/homefeed", query)   # 自动带 shield
```

## 6. 脚本索引

| 脚本 | 用途 |
|------|------|
| `hooks/shield_storage_probe.js` + `scripts/run_shield_probe.py` | dump keychain+NSUserDefaults+currentToken; 定位存储(只读) |
| `hooks/shield_backup.js` / `scripts/run_shield_backup.py` | 精确备份(未用, probe 已含备份) |
| `capture/shield_storage_backup.json` | **token+device_id 备份(可恢复)** |
| `hooks/shield_clear_persist.js` | SecItemDelete xy_sc_sh_tk(rpc.clear) |
| `hooks/shield_capture_only.js` | 读拦截 + setToken/SSL capture |
| `hooks/shield_flush_trigger.js` | flushCache/setup rpc 触发 + capture |
| `hooks/shield_restore.js` | 恢复 token+device_id 到 keychain(rpc.restore, NSData alloc+initWithBase64) |
| `hooks/shield_fresh_install_capture.js` | **首装抓包**(setToken + recentR 回看, 定位下发端点) |
| `scripts/run_shield_capture_blocked.py` / `run_clean_capture.py` / `run_flush_trigger.py` / `run_shield_two_phase.py` | 各实验 runner |

## 7. 备份/恢复(真机已恢复验证)

实验中 flushCache 删了真机 keychain token。已用 `shield_restore.js` 从 `capture/shield_storage_backup.json` 恢复:
- SecItemAdd xy_sc_sh_tk (v_Data=backup raw) + xy_sc_sh_tk_k (v_Data=backup device_id)。
- 验证: spawn fresh → `+[XYSSHandle currentToken]` = `4JF52phcdJ7s...`(与备份一致) ✓。

恢复命令(若再次清空):
```python
# hooks/shield_restore.js + rpc.restore(tokB64, didB64)
import json
bk = json.load(open("capture/shield_storage_backup.json"))
tokB64 = bk["xy_sc_sh_tk"]["v_data_b64"]      # base64 of 96B raw
didB64 = bk["xy_sc_sh_tk_k"]["v_data_b64"]    # base64 of 36B ASCII UUID
# spawn App → attach → load shield_restore.js → rpc.exports.restore(tokB64, didB64)
```

## 8. 关键坑(避)

- `kCFBooleanTrue` 在 spawn resume 前注入拿不到有效指针(Number/CF 对象未就绪, msgSend 返回垃圾 0x1580 → setObject:forKey: retain 崩)。**keychain query 不用 bool**(r_Attributes/r_Data 可省, 只看 st), checkExists/clear 只设 class+acct+svce。
- `SecItemDelete` 带 agrp 在 spawn A 早期返回 -25300(access group 时机问题); 用 hook SecItemCopyMatching 读拦截更可靠。
- frida17 无 `atob`/`Memory.readByteArray`; NSData base64 用 `alloc + initWithBase64EncodedString:options:`(非 dataWithBase64EncodedString)。
- objc_msgSend NativeFunction 严格 arity: 0参方法用 f_msgSend(self,sel), 1参 f_msgSend2, 2参 f_msgSend3 — aliasing 错误会导致 "bad argument count" 或 0x1580 崩。
- backtrace 必须 `Backtracer.FUZZY`(ACCURATE 抛异常被空 catch 吞 send)。
- 清存储实验是 App 自身合法 token 失效处理, 不触服务端风控(非伪造签名重试); 仍单次/间隔久。

## 9. 下一步(优先级)

1. **定位下发端点**(解锁一切): 卸载重装首装抓包(`shield_fresh_install_capture.js`)→ setToken 触发时 recentR 回看 → 解 h2 HPACK 拿 :path/:authority。
2. 写 `scripts/shield_token_fetch.py`(端点定位后): 伪设备 register→调端点→取 token。
3. 接入 `xhs_device.py` 自测 homefeed 406→200 + items(端点定位后)。
