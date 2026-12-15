# TLS_FINGERPRINT — TikTok 注册/上报链 传输层指纹复刻（族 A）

状态：**完成**（2026-10-18，tls-layer）
判据：① 生成的 ClientHello 用 `tk_ja3`/`tk_ch_profile` 解析后
JA3n md5 == `aa50c12a5dfa717d9d6ab34e97de79d5`；② 对 TikTok
`log-boot.tiktokv.com` 完成 TLS1.3 握手并收到 HTTP 响应头（任意状态码）。
两条判据**均已实测通过**（TikTok 共 2 次连接，预算 3 次）。

---

## 1. 目标指纹来源

真机抓包（iOS TikTok 43.8.0，2026-10-18）：

- `projects/tiktok/artifacts/clienthello_20261018_181826.json`（12 条 CH）
- `projects/tiktok/artifacts/clienthello_profile_20261018_181826.json`（3 个指纹族）

**族 A**（注册/上报 boot 链，6 条 CH，5 个 SNI，结构 6/6 完全一致）：

| SNI | 用途 |
| --- | --- |
| `ugattribution-boot.tiktokv.com` | 归因上报 boot |
| `log16-normal-useast5.tiktokv.us` | 日志上报 |
| `lf16-gecko-source.tiktokcdn.com` | Gecko 资源 |
| `mssdk-boot.tiktokv.com` | mssdk boot |
| `jsb-boot.tiktokv.com` | JSB boot |

```
JA3n   = 771,4867-4865-4866-52393-52392-49195-49199-49196-49200-49171-49172-156-157-47-53,
         0-23-65281-10-11-35-16-5-13-18-51-45-43-27-17513-21,29-23-24,0
JA3n md5 = aa50c12a5dfa717d9d6ab34e97de79d5      （15 ciphers / 16 exts）
JA4_a   = t13d1516h2                              （推导值，JA4_b/c 未实现，见 §7）
record  = 517 B（handshake 512 B，padding 补到固定长度）
```

（另外两族是 CDN 静态资源域 `v16m/v15m.tiktokcdn.com`，与注册链无关，未复刻。）

## 2. 族 A 逐字节结构（实测，6/6 一致）

```
record  : 16 03 01 <u16 len>                  # record version 用 0x0301（boringssl 风格）
handshake: 01 <u24 body_len>                  # 总长恒 512 B
legacy_version: 0303
random: 32 B 随机
session_id: len=32 全随机                      # TLS1.3 middlebox-compat
cipher_suites (16):
  [GREASE],
  0x1303 TLS_CHACHA20_POLY1305_SHA256 | 0x1301 TLS_AES_128_GCM_SHA256 |
  0x1302 TLS_AES_256_GCM_SHA384,
  0xCCA9/0xCCA8 ECDHE-*-CHACHA20-POLY1305,
  0xC02B/0xC02F/0xC02C/0xC030 ECDHE-*-AES{128,256}-GCM,
  0xC013/0xC014 ECDHE-RSA-AES{128,256}-CBC-SHA,
  0x009C/0x009D RSA-AES{128,256}-GCM, 0x002F/0x0035 RSA-AES{128,256}-CBC-SHA
compression: 00
extensions（18 个，顺序固定）:
  1  GREASE          len 0
  2  0    SNI        0000...<host_name>
  3  23   EMS        len 0
  4  65281 reneg_info 00
  5  10   groups     0008 + [GREASE, 29 x25519, 23 P-256, 24 P-384]
  6  11   ec_fmt     01 00
  7  35   ticket     len 0
  8  16   ALPN       000c 02"h2" 08"http/1.1"
  9  5    status_req 01 0000 0000（OCSP）
 10  13   sig_algs   0010 + [0403,0804,0401,0503,0805,0501,0806,0601]
 11  18   SCT        len 0
 12  51   key_share  0029 + {GREASE,1B:00} + {001d,0020,x25519 公钥}
 13  45   psk_modes  01 01（psk_dhe_ke）
 14  43   versions   06 + [GREASE, 0304, 0303]
 15  27   cert_comp  02 0002（只 brotli）
 16  17513 ALPS      0003 02"h2"
 17  GREASE          len 1（1B 00）
 18  21   padding    全 0，长度 = 512 - 其余部分（族 A 实测 184~195）
GREASE 槽位（RFC 8701，值从 16 个合法 GREASE 独立随机）：
  cipher[0] / ext[0] / ext[-2] / supported_groups[0] 与 key_share[0]（同一值）/ versions[0]
```

## 3. 实现（全部自写，不依赖 ssl/curl/requests）

| 文件 | 职责 |
| --- | --- |
| `projects/tiktok/scripts/tk_tls13_ch.py` | **族 A ClientHello 构造器**：GREASE/keyshare/padding 参数化，含 `validate_against_family_a()`（用 tk_ja3+tk_ch_profile 解析对拍）与 `compare_with_capture()`（与抓包逐字节模板对拍） |
| `projects/tiktok/scripts/tk_tls13.py` | **TLS1.3 客户端**：X25519 + HKDF-SHA256/384 密钥调度 + AES-128/256-GCM / ChaCha20-Poly1305 记录层；Finished 双向校验；CertificateVerify 验签；middlebox-CCS / 证书压缩 / NewSessionTicket / KeyUpdate / alert 处理；HTTP 代理 CONNECT 隧道 |
| `projects/tiktok/scripts/tk_h2.py` | **HTTP/2 客户端（h2 库）**：Chromium 风格 preamble（SETTINGS 65536/0/1000/6291456/262144 + 1 个 GREASE setting；WINDOW_UPDATE=15663105）；ALPN 为 http/1.1 时回退最小 HTTP/1.1 |
| `projects/tiktok/scripts/tk_tls13_probe.py` | **总验证脚本**：离线 CH 对拍 + Cloudflare 阳性对照 + TikTok 无签名连通验证（硬预算 ≤3 次），产出 `artifacts/tls_fingerprint_*.json` |

关键实现点：

- TLS1.3 密钥调度（RFC 8446 §7.1）：`HKDF-Extract(0,0)` → `derived` →
  `handshake_secret` → `c/s hs traffic` → `derived` → `master_secret` →
  `c/s ap traffic`；`HKDF-Expand-Label` 为手写（extract/expand 分离）。
- 记录层：外层恒为 `17 03 03`，AEAD nonce = iv XOR (0^4 || seq^8)，AAD = 外层
  记录头；inner plaintext = content || type || zeros；收发 16KB 分片。
- 证书压缩（RFC 8879）：brotli/zlib 解压；实测 **Cloudflare 边缘节点的
  CompressedCertificate 在 5B 标准头后多 3B（压缩长度）**，实现按偏移 0..8
  容错并在 artifact 记录 `cert_compression_meta.offset`。
- CertificateVerify：用叶子证书公钥验签（64×`0x20` + context + `0x00` +
  transcript-hash），作为握手完整性自检；不做 WebPKI 链信任校验。
- H2 preamble 手工拼帧：本机 `hyperframe 6.1.0` 序列化 SETTINGS 时对
  >0xFF 的 setting id 有 `&0xFF` 截断，导致 GREASE setting 不能走 h2 序列化，
  故首帧 SETTINGS 用 `struct.pack('!HL', ...)` 手工拼（内容仍是 Chromium 风格）。

## 4. 对拍结果（离线，可复跑）

```powershell
# 5 个族 A SNI × N 轮构造 + tk_ja3/tk_ch_profile 42 项检查
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_tls13_ch.py --selftest --rounds 2
# 与 2026-10-18 抓包 6 条族 A CH 逐字节模板对拍（屏蔽 random/session_id/x25519 公钥）
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_tls13_ch.py --diff-capture
```

结果（证据：`artifacts/tls_fingerprint_ch_selftest_20261018_184150.json`、
`artifacts/tls_fingerprint_ch_diff_20261018_184212.json`）：

- `--selftest`：5 SNI × 2 轮全部 `ok=True`；JA3n/JA3n md5/扩展顺序/固定扩展
  长度/GREASE 槽位/ALPN/sig_algs/record=517B/handshake=512B/padding 全对齐
  （42/42 项）。
- `--diff-capture`：**6/6 条真实 CH 屏蔽随机字段后逐字节相等**
  （template sha256 一致，`first_diff=None`）。padding 长度也逐域复现：
  ugattribution/log16/lf16/mssdk/jsb = 185/184/184/193/195。
- 逐连接随机字段（random/session_id/x25519/GREASE 值）按真机同样独立随机；
  因此**裸 JA3（含 GREASE）逐连接不同、归一化 JA3n 恒定**。

## 5. 连通验证（实网，经 Clash `http://127.0.0.1:7892` CONNECT 隧道）

```powershell
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_tls13_probe.py --proxy http://127.0.0.1:7892
```

证据：`artifacts/tls_fingerprint_20261018_184734.json`、
`artifacts/tls_fingerprint_20261018_184748.json`（两次独立运行均成功）。

| 目标 | 结果（两次运行一致） |
| --- | --- |
| `www.cloudflare.com`（阳性对照） | TLS1.3 · `TLS_CHACHA20_POLY1305_SHA256` · ALPN `h2` · HTTP/2 **200**（HTML 1.33MB）；证书 `CN=www.cloudflare.com`（GTS WE1）；CertificateVerify(ECDSA-P256-SHA256) ok；Server Finished ok；服务端用 brotli 压缩证书（3B 非标偏移，已兼容） |
| `log-boot.tiktokv.com`（判据） | TLS1.3 · `TLS_CHACHA20_POLY1305_SHA256` · ALPN `h2` · HTTP/2 **404**（`server: TLB`，带 `x-tt-trace-host/x-tt-trace-id/x-tt-logid/x-tt-traceflag` 响应头 / 144B HTML）；证书 `CN=*.tiktokv.com`（RapidSSL TLS ECC CA G1 / DigiCert）；CertificateVerify ok；Server Finished ok；握手 ~770–790ms |
| TikTok 尝试次数 | **2 / 3**（每次均为 1 次连接成功，无重试；均为无签名/无 cookie 的 `GET /`） |

TikTok 404 是边缘 TLB 对 `GET /` 的正常路由响应（该 host 只有业务 POST 端点），
**响应头到达即证明 TLS1.3+HTTP/2 传输层可用**，符合任务判据。

## 6. 已知差异清单

| 范围 | 现状 | 影响 |
| --- | --- | --- |
| ClientHello 结构 | **无差异**：族 A 5 SNI 与 6 条真机 CH 逐字节模板相等 | 无 |
| 逐连接随机量 | random/session_id/x25519/GREASE 值独立随机（与真机同分布） | JA3n/JA4_a 不变；裸 JA3 逐连接变化（真机同样如此） |
| 证书信任 | 只做 CertificateVerify 验签，不校验证书链信任/OCSP | 对服务端不可见；如需严格校验可加链验证 |
| HRR / 0-RTT / PSK 恢复 | 不支持 HRR（族 A 已带 x25519 keyshare，正常不触发）；CH 无 `pre_shared_key`（与抓包一致），不做 ticket 恢复 | 指纹不受影响；不支持 0-RTT |
| 协议版本 | 只实现 TLS1.3（族 A 实测服务端均协商 0304） | 若目标域仅 TLS1.2 会显式报错 |
| HTTP/2 层 | SETTINGS/WINDOW_UPDATE 按 Chromium 常用值近似 + GREASE setting；**非逐帧复刻**（HPACK 动态表、优先级/其它帧、TikTok App 请求头集合未复刻） | 属 L7 指纹，TLS 层指纹不受影响；如后续要过 H2 指纹检测需另做 |
| QUIC/HTTP3 | 未覆盖（本任务材料为 TCP+TLS CH；TikTok 部分域可能走 QUIC） | 注册链 boot 域实测为 TCP TLS，暂不影响 |
| 业务签名/设备字段 | **不发送**：无 Cookie、无 `X-Gorgon/X-Argus/X-Khronos`、无 body、无 tc-data | 按任务边界，业务层由后续任务接入 |

## 7. 复现命令

```powershell
cd E:\PythonCodeObject1\ios_reverser_opus

# 1) 单条 CH 生成 + 对拍（打印 42 项检查与 record hex）
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_tls13_ch.py --host log-boot.tiktokv.com --hex

# 2) CH 自测 / 与抓包逐字节模板对拍
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_tls13_ch.py --selftest --rounds 3
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_tls13_ch.py --diff-capture

# 3) 仅 TLS1.3 握手（打印 ServerHello/证书/Finished/密钥调度摘要）
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_tls13.py --host www.cloudflare.com --proxy http://127.0.0.1:7892

# 4) 完整 TLS+H2 请求
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_h2.py --host log-boot.tiktokv.com --path / --proxy http://127.0.0.1:7892

# 5) 总验证（离线对拍 + Cloudflare + TikTok 无签名连通，TikTok 硬预算 ≤3）
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_tls13_probe.py --proxy http://127.0.0.1:7892
```

## 8. 上游接入（给注册主链的接口）

```python
import sys; sys.path.insert(0, r'projects/tiktok/scripts')
import tk_h2

res = tk_h2.connect_and_request(
    'mssdk-boot.tiktokv.com', path='/', method='POST',
    headers=[['content-type', 'application/json'], ['x-ss-stub', '<sig>'], ...],
    body=b'...',
    proxy='http://127.0.0.1:7892',
    timeout=20,
)
# res['tls']     : TLS 握手/证书/ALPN/CH 指纹信息（ch.record_hex 即实际发出的 CH）
# res['response']: {'status','headers','body_hex','body_text'}
```

- 请求头/签名/cookie 由业务层注入；本模块只保证 **CH/TLS/H2 传输层与族 A 一致**。
- 若需保持同域多请求，可直接复用 `tk_tls13.TLS13Connection` + `tk_h2.request()`；
  当前未实现连接池/会话恢复（ticket），单请求短连接即可满足注册链。
- Cloudflare 类节点的证书压缩非标封装已容错；真实边缘节点是否用压缩证书由服务端决定
  （TikTok 实测未压缩）。

## 9. 证据文件

| 文件 | 内容 |
| --- | --- |
| `artifacts/tls_fingerprint_ch_selftest_20261018_184150.json` | 5 SNI × 2 轮 CH 自测（42 项检查/条） |
| `artifacts/tls_fingerprint_ch_diff_20261018_184212.json` | 与真机 6 条族 A CH 逐字节模板对拍 |
| `artifacts/tls_fingerprint_20261018_184734.json` | 总验证运行 #1（Cloudflare 200 + TikTok 404） |
| `artifacts/tls_fingerprint_20261018_184748.json` | 总验证运行 #2（复现性） |
| `artifacts/tls_fingerprint_sample_ch.hex` | 一次 `log-boot.tiktokv.com` CH 的完整 record hex（517B） |
| `artifacts/tls_fingerprint_dbg_compcert.bin` | Cloudflare 非标 CompressedCertificate 原始消息（排障留证） |
