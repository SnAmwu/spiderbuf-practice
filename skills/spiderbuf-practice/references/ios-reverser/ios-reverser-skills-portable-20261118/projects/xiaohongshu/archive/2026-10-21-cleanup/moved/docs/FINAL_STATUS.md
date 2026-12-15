# 小红书 x-mini-* 签名还原 — 最终交付状态

> App: `com.xingin.discover` iOS15.7.2/iPhone7P;tihalo SDK v2.2.27, app_id ECFAAF02
> 二进制: `ipa/discover.decrypted` (397MB thin arm64, cryptid=0)

## 纯 Python 还原状态

| 参数 | 状态 | 方法 | 验证 |
|------|------|------|------|
| **x-mini-sig[0:16]** | ✅ 纯算 | X26 lane16：`aft[i]=x[B_i-7]^x[B_i]^x[B_i+1]`；素材 `HMAC[:16],SHA(P1)[:16]` | lane16 **28/28**；combined_spawn 整段对拍 |
| **x-mini-sig[16:32]** | ✅ 纯算 | SHA256(P1)[16:32] | 铁证 |
| **x-mini-nsig[0:16]** | ✅ 纯算 | X26 A-lane16：`aft[i]=x[A_i-7]^x[A_i]^x[A_i+1]`；素材 `HMAC[:16],SHA(body)[:16]` | lane16 **28/28**；combined **73/73** |
| **x-mini-nsig[16:32]** | ✅ 纯算 | HMAC(NONC_key,P2)[16:32] | 铁证 |
| **x-mini-s1 (56B载荷)** | ✅ 纯算 | `digest=SHA256(P1\|\|LE32(ctr))`；pay56 经 **XVM** host interpreter | `s1_xvm_interp.py` gold `pay_match=True`；`e2e_pure_home.json` 纯算 `code=0` |
| **x-mini-mua JSON头** | ✅ 纯算 | repro_fields (byte-exact) | 铁证 |
| **xy-common-params** | ✅ 纯算 | ASCII排序 k=v | 铁证 |
| **KDF 密钥链** | ✅ 纯算 | root→EPOC→NONC/TOKN HMAC | 铁证 |
| **x-mini-gid** | ② 采集 | SHA-224 设备指纹, 采样即得 | - |
| **x-mini-mua 密文(384/400B)** | ✅ 纯算 | X25519(priv,PEER)→AES-128-CBC(zlib(env)) | muakdf 铁证 |
| **shield** | ✅ 纯算 | XYSS：白盒AES(deviceId,token)→变种MD5→RC4 打包 | 61/61 抓包对拍（完整 body） |

## 签名算法结构

### preimage
```
P1 = METHOD \n path \n query \n SHA256(body).hex() \n mua_full
P2 = P1 \n <ms_timestamp> \n <nonce> \n S2
```

### KDF (全 HMAC-SHA256)
```
ROOT = 029e212aad7ba2892807b2ef9d878ecf5303aeabee4da2664ef8a05a0a48c60f (固定)
EPOC_key = HMAC(ROOT, "EPOC" + LE_u32(unix_day))     # 每日轮换
NONC_key = HMAC(EPOC_key, "NONC" + nonce_hex)
TOKN_key = HMAC(EPOC_key, "TOKN" + nonce_hex)
```

### sig/nsig/s1 first-half
底层确有 GF(2⁸) 网络（见 `binary_analysis/gf_dag.md`、`scripts/gf_sig_engine.py`）。

**2026-07-14 进展（sig + nsig first-half 全闭合）**:
- `x25 = sp+0x21c8` → `x25+0x420 = sp+0x25e8`（SHA256_Final 输出缓冲）
- **银行素材（离线）**:
  - `bank_a` @inject-A = `HMAC(NONC_key, P2)[0:16]`
  - early `bank_b` = `SHA256(body)[0:16]`（空 body 为 e3b0c442…）
  - late `bank_b` @inject-B = `SHA256(P1)[0:16]`（preimage 即 P1；7/7）
- **sig[0:16]** = B-lane16（`LANE_BASES`）→ `sig_first_half_from_materials`
  - 补洞：`GF(0x1B,CF0)→E5A`、`GF(0x1B,D80)→DDA`
  - lane16 **28/28**；combined **73/73**
- **nsig[0:16]** = A-lane16（`A_LANE_BASES`）→ `nsig_first_half_from_materials`
  - hexenc `@0x281ada0` 编码的是 `x29-0x90`（HMAC 缓冲经 A-lane 整段改写）
  - A 区缺口：镜像 B inject0 的 `GF(0x05/FE/F8/82,[0])→{0x4E,0x6E,0x8E,0x2E}` + `GF(0x1B,0x350/0x3E0)`
  - lane16 **28/28**；combined **73/73**；已接入 `xhs_sign.py`
- **s1 已闭合（2026-07-15 后续）**: `s1_xvm_interp.dig_to_pay56` 已还原 call#9 / host call / linmem 窗口，`xhs_sign.compute_s1_payload(p1=...)` 默认走 XVM，不再依赖 `S1_COEFFS`。

### x-mini-s1 结构（2026-07-14 铁证）
```
P1 = METHOD \n path \n query \n SHA256(body).hex() \n mua_full   # 与 sig 同一 preimage
join @0x2812c80 → assembler @0x982d20 (CFF/白盒) → 62B:
  BE_u16(counter) || 00 00 00 01 || pay56
pack: hdr5(=counter||00 00 00) || src57(=01||pay56)  ; memcpy@0x983160
b64:  自定义 Base64 @0x91d780 (非 Foundation)
首写 header: dict-set @0x282502c / setValue
```
产物：`hooks/agent/s1_preimage.js`、`capture/s1_preimage.json`、`capture/s1_asm.json`

闭合证据见 `docs/s1_src_provenance.md`：
- 扩 `o_1024` 查表窗口后 `pay56==gold`
- `call#1=gf_mul(a,b)`，`call#5=time.sec`，`call#6=0`
- 真机重采会话后，主机全套纯算 homefeed `code==0`


## mua 密文（已破）

详见 `docs/mua_cipher.md`。摘要：
- 头字段 `k` = **X25519 公钥**（不是 AES key）；`s` = 16B 会话盐
- `AES key||iv = X25519(session_priv, PEER_PUB)`，PEER 硬编码于二进制
- 明文 = 设备 env JSON → zlib → PKCS7 → AES-128-CBC
- 纯算：`scripts/mua_crypto.py` + `XHSSigner(session_priv=..., env_fp=...)`

## 交付文件

- `scripts/xhs_sign.py` — 统一签名器 (XHSSigner 类，含 mua 纯算)
- `scripts/mua_crypto.py` — mua X25519/AES 管线
- `scripts/shield_crypto.py` — iOS shield / XYSS 纯算（见 `docs/shield.md`）
- `scripts/gf_engine.py` — GF(2⁸) 运算引擎
- `scripts/gf_sig_engine.py` — sig/nsig X26 lane16 纯算
- `scripts/s1_xvm_interp.py` — s1 XVM host interpreter
- `scripts/repro_fields.py` — mua JSON / xy-params 复现
- `scripts/e2e_pure_home.py` — 主机纯算 homefeed 单次 e2e
- `docs/mua_cipher.md` — mua 密文算法说明
- `docs/shield.md` — shield / XYSS 纯算说明

## E2E 验证

- 本地 smoke：`mua_crypto.py` / `xhs_sign.py` / `s1_xvm_interp.py` / `shield_crypto.py` 全通过。
- 真实接口证据：`artifacts/e2e_pure_home.json` 显示纯算头部、HTTP 200、业务 `code=0`、`success=true`。
- 旧训练系数、旧 mock e2e、Frida 探针已归档到 `archive/2026-07-27-scripts-cleanup/`，当前入口见 `docs/SCRIPT_INDEX.md`。
