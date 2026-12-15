# 小红书 x-mini-* 纯算还原 —— 进展与交接

> 目标:纯 Python 复现 homefeed 动态加密参数(x-mini-sig/nsig/s1/mua)。
> App `com.xingin.discover` iOS15.7.2/iPhone7P;二进制 `ipa/discover.decrypted`(397MB thin arm64,cryptid=0)。tihalo SDK v2.2.27,app_id ECFAAF02。

## 🔑 已破解(全部 Python 字节级验证)

### preimage 结构

```
P1 = METHOD "\n" path "\n" query "\n" SHA256(body).hex() "\n" mua
P2 = P1 "\n" <毫秒时间戳> "\n" <nonce> "\n" "S2"
```

- query:GET 的 URL query 明文(ASCII 排序 &-拼 kv);POST 走 body,query 段空。
- SHA256(body):GET 无 body → SHA256("")=`e3b0c442...`;POST → SHA256(请求体),已验证(如 SHA256("actionCode=GiftPrizeListAction")=`1a77e03a...`)。
- mua:x-mini-mua 头完整值(906B 量级)。nonce = mua JSON 的 `n` 字段(每请求 16B/32hex)。

### KDF 密钥派生链(HMAC-SHA256,E2E 闭合,`scripts/xhs_sign.py` 已复现)

```
root_key = 029e212aad7ba2892807b2ef9d878ecf5303aeabee4da2664ef8a05a0a48c60f   # 固定根密钥(二进制内)
EPOC_key = HMAC(root_key, b"EPOC" + LE_u32(day))    # day = Unix 纪元天数(每日轮换;2026-07-13=20646)
NONC_key = HMAC(EPOC_key, b"NONC" + nonce_hex)
TOKN_key = HMAC(EPOC_key, b"TOKN" + nonce_hex)
```

EPOC_key(20646)=`c4f8f0fb913fbbd0...` 已 root 纯推导验证 ✓。

### 签名半段(已铁证)

- `x-mini-sig[16:32]  = SHA256(P1)[16:32]`              (40/40)
- `x-mini-nsig[16:32] = HMAC(NONC_key, P2)[16:32]`      (E2E 复现闭合)

## ⏳ 待逆(first-half + s1 + mua 密文)

### sig[0:16] / nsig[0:16](16B,主攻)

已排除:SHA256/HMAC-SHA256(root/EPOC/NONC/TOKN × P1/P2)全窗口、MD5/SHA1/SM3/HMAC-MD5/HMAC-SHA1(P1/P2)、mua.o/mua.n、h_sha/h_hmac 组合。
**最强线索**:lib1 **SHA-1**(0x92db6c)签名期调 **874 次**(远超其他)→ first-half 极可能是 **SHA1 的某 16B 窗口**,但消息非 P1/P2(疑 KDF-keyed 或对中间摘要再 hash)。
下一步:干净抓 lib1 SHA1 I/O(**注意 update 0x92fa8c 共享,ctx state 偏移需重定;上次 Python SHA1(msg)≠state 说明重构错**);或读组装函数 **0x281372c**(IDA 无法反编译该区,需 capstone 硬读或强制分析)。

### tihalo 静态 hash 库(**非 CommonCrypto**,故 CC hook 抓不到)

| 库 | compress | update | final | 算法 |
|----|----------|--------|-------|------|
| lib2@0x28 | 0x2848584 | 0x28484ac(ctx,data,len) | 0x2848e94(ctx@X0,out@X1) | SHA256;主力,homefeed 用 |
| lib1@0x92 | 0x92f028 | 0x92fa8c(shared) | 分发器 0x929754 | type3=MD5(0x92983c,0x242070db)/type4=SHA1(0x92db6c,0x5a827999)/type5,6=SHA256 |
| HMAC | — | — | — | **0x28240cc**(key32@a1,msg@a2,len@a3,out@a4);ipad/opad NEON |

签名组装函数 = **0x281372c**(0x1c1c 大函数,含 KDF+SHA256+HMAC+拼装;IDA 该区未分析)。
红鲱鱼(签名不用):SM3 0x19b8264/0x2702eb0/0xf0fae0;SHA256 0x8d5980;CC_SHA256/MD5(DNS/TLS/ColorSync)。

### 字段总表

| 参数 | 形态 | 状态 |
|------|------|------|
| x-mini-sig | 64hex=32B | [16:32]✅ [0:16]⏳ |
| x-mini-nsig | 64hex=32B | [16:32]✅ [0:16]⏳ |
| x-mini-gid | 56hex=28B | SHA-224(同 tihalo 库,digestlen=28);近稳定 |
| x-mini-s1 | base64 84字符 | 2B递增计数+载荷;待逆 |
| x-mini-mua | JWT式 b64url(JSON).b64url(cipher). | JSON 段可复现;尾密文待逆 |
| xy-common-params | 明文kv | 可复现 |

mua JSON:a=ECFAAF02 c=递增计数 i=2 k=设备key(64hex稳) m=ms时间戳 n=nonce(32hex) o=16B(22b64) p=i s=会话盐(32hex稳) u=装机id(40hex稳) v=2.2.27。

## 环境接续

- **IDA**: `discover.decrypted.i64` MCP 端口 **13339**(select_instance)。auto_analysis 未全:0x8d/0x92/0x28/0xf0 区可反编译;0xbec/0xddf/0x281372c/高地址区 decompile 失败。
- **真机**: iPhone7P;**spawn 优先**(后台挂起→attach os/kern failure)。`get_device('RETIRED_DEVICE_UDID')`;frida17 需 frida-objc-bridge@8.0.6 + `.venv/Scripts/frida-compile`。runner:`scripts/run_spawn.py <agent_c.js> [dur]`。
- **抓取**: `capture/*.json`。关键:`combined_spawn.json`(P2+HMAC+sig 同会话)、`hmaccap_spawn.json`(KDF 链)、`sha2final_spawn.json`(P1→SHA256)。
- **复现**: `scripts/xhs_sign.py`(preimage+KDF+2半段,自测 EPOC_key 通过)。Python: hashlib + `scripts/sm3_mod.py`。

## 下一步

1. **[主攻]** 定 sig[0:16]/nsig[0:16]:干净抓 lib1 SHA1(0x92db6c)I/O(修 ctx 处理);或 capstone 硬读 0x281372c 组装逻辑。
2. 补全 `xhs_sign.py` first-half → 纯 Python 复现 sig/nsig → **单次** e2e 游客 homefeed 验证(§6 禁高频)。
3. s1(计数+载荷)、mua 尾密文。

## 纪律

- 本地真实项目,不触发安全策略:不高频 spawn、不伪造高频请求、不动账号态。spawn 单次干净;e2e 最后只单次验证。
